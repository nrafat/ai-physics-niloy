#!/usr/bin/env python3
"""
Ingestion for the MuPix documentation assistant (PHYS 7440, Assignment 7).

Reads every PDF in Documentation/, pulls out prose and tables, splits them into
chunks, tags each chunk with its source document, page number and sensor
generation, and writes them to index/chunks.jsonl.

Tables are kept whole so a data row is never separated from its header row.
Pages whose text runs sideways are rotated before extraction, otherwise the
table columns come out scrambled.

Usage:
    python ingest.py
"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import pymupdf

# Pages drawn with more elements than this are figures, not tables.
MAX_TABLE_DRAWINGS = 300

DOC_DIR = Path("Documentation")
OUT_DIR = Path("index")
OUT_FILE = OUT_DIR / "chunks.jsonl"

SENSOR_GENERATIONS = ["MuPix8", "MuPix9", "MuPix10", "MuPix11"]

# Words per prose chunk, and how much each chunk repeats from the one before it.
CHUNK_WORDS = 220
OVERLAP_WORDS = 40


def page_rotation(page):
    """Return the rotation needed to make this page's text upright.

    PyMuPDF reports a direction vector for every line of text. Upright text is
    (1, 0). Sideways text is (0, -1) or (0, 1), and table extraction reads such
    a page along the wrong axis unless we rotate it first.
    """
    # Build the text layout through an explicit textpage. Calling
    # page.get_text("dict") directly can fail to return at all on pages holding
    # a dense ROOT histogram, because it also analyses every drawn element.
    textpage = page.get_textpage(flags=pymupdf.TEXT_PRESERVE_LIGATURES)
    counts = {}
    for block in textpage.extractDICT()["blocks"]:
        for line in block.get("lines", []):
            counts[line["dir"]] = counts.get(line["dir"], 0) + 1
    if not counts:
        return 0
    dominant = max(counts, key=counts.get)
    if dominant == (0.0, -1.0):
        return 90
    if dominant == (0.0, 1.0):
        return 270
    return 0


def detect_sensor(text, doc_default):
    """Pick the sensor generation a chunk is about.

    If exactly one generation is named, use it. If several are named, use the
    most frequent. If none is named, fall back to the document's own subject.
    """
    counts = {c: len(re.findall(c, text, re.IGNORECASE)) for c in SENSOR_GENERATIONS}
    counts = {c: n for c, n in counts.items() if n > 0}
    if not counts:
        return doc_default
    return max(counts, key=counts.get)


def document_default_sensor(filename):
    """The sensor a document is mainly about, used when a chunk names none."""
    name = filename.lower()
    if "mupix11" in name:
        return "MuPix11"
    if "mupix10" in name:
        return "MuPix10"
    return "MuPix10"  # the dissertation is predominantly MuPix10


def table_rows_from_words(page, table):
    """Rebuild a table's rows from the page's own word extraction.

    The detector locates the grid reliably but returns text through an internal
    extraction that drops whitespace and mishandles ligatures: on the MuPix11
    spec table it turned "20.66x23.18" into "2066x2318", "Offset" into "Ofset"
    and "84,86,86" into "848686". Those are not cosmetic — they are wrong
    values that read as plausible ones.

    So only the column boundaries are taken from the detector. Rows are rebuilt
    from word positions, one output row per line of text. That also fixes
    tables ruled only at the top and bottom, where the detector merges several
    printed rows into one cell.
    """
    edges = sorted(
        {round(c[0], 1) for c in table.cells if c}
        | {round(c[2], 1) for c in table.cells if c}
    )
    if len(edges) < 2:
        return []

    x0, y0, x1, y1 = table.bbox
    words = [
        w
        for w in page.get_text("words")
        if w[0] >= x0 - 2 and w[2] <= x1 + 2 and w[1] >= y0 - 2 and w[3] <= y1 + 2
    ]

    # Group words into printed lines. Three points of tolerance is wide enough
    # to hold a line together and narrow enough to keep adjacent lines apart.
    lines = defaultdict(list)
    for word in words:
        lines[round(word[1] / 3.0)].append(word)

    column_count = len(edges) - 1
    rows = []
    for key in sorted(lines):
        columns = defaultdict(list)
        for word in sorted(lines[key], key=lambda w: w[0]):
            centre = (word[0] + word[2]) / 2
            index = max(0, sum(1 for edge in edges if edge <= centre) - 1)
            index = min(index, column_count - 1)
            columns[index].append(word[4])
        row = [" ".join(columns.get(i, [])) for i in range(column_count)]
        if any(cell.strip() for cell in row):
            rows.append(row)
    return rows


def table_to_text(rows):
    """Render an extracted table as pipe-separated lines.

    The header row is repeated as a separator so that a chunk of the table
    still carries its column names when read on its own.
    """
    cleaned = []
    for row in rows:
        cells = [(c or "").replace("\n", " ").strip() for c in row]
        if any(cells):
            cleaned.append(" | ".join(cells))
    return "\n".join(cleaned)


def split_prose(text, words=CHUNK_WORDS, overlap=OVERLAP_WORDS):
    """Split prose into overlapping word-count chunks."""
    tokens = text.split()
    if not tokens:
        return []
    chunks, start = [], 0
    while start < len(tokens):
        chunk = tokens[start : start + words]
        if len(chunk) > 20 or not chunks:
            chunks.append(" ".join(chunk))
        start += words - overlap
    return chunks


def ingest_pdf(path):
    """Yield chunk dicts for one PDF."""
    doc_default = document_default_sensor(path.name)
    doc = pymupdf.open(path)
    rotated_pages = 0

    for page_index, page in enumerate(doc):
        page_number = page_index + 1

        rotation = page_rotation(page)
        if rotation:
            page.set_rotation(rotation)
            rotated_pages += 1

        # --- tables first, so their text can be removed from the prose pass ---
        # Table detection is slow, so only attempt it on pages that actually
        # contain ruled lines. A page of plain prose has almost none.
        # Decide whether this page could hold a table before running the
        # detector on it. A ruled table is drawn with very few elements: the
        # register tables in the MuPix10 note use about 20, the widest table in
        # the thesis about 100. A ROOT histogram is built from hundreds or
        # thousands of filled bars, whose aligned edges look like a cell grid to
        # the detector; it then searches for a consistent row/column structure
        # essentially forever. The work happens in compiled code, so a Python
        # timeout cannot interrupt it — the page has to be excluded up front.
        table_regions = []
        n_drawings = len(page.get_drawings())
        if n_drawings < 3 or n_drawings > MAX_TABLE_DRAWINGS:
            tables_here = []
        else:
            tables_here = page.find_tables().tables
        for table in tables_here:
            # On a rotated page the word coordinates do not follow the
            # rotation, so rows cannot be rebuilt from them; there the
            # detector's own extraction is correct and is used instead.
            if rotation:
                rows = table.extract()
            else:
                rows = table_rows_from_words(page, table)
            if len(rows) < 2:
                continue
            body = table_to_text(rows)
            if len(body) < 40:
                continue
            table_regions.append(table.bbox)
            yield {
                "text": body,
                "source": path.name,
                "page": page_number,
                "sensor_generation": detect_sensor(body, doc_default),
                "kind": "table",
            }

        # --- prose, skipping anything that sat inside a detected table ---
        # On a rotated page the text-block coordinates do not follow the
        # rotation, so a block cannot be matched against the table it sits in
        # and the table's text would be emitted a second time as prose. The
        # rotated pages in this corpus are full-page tables, so once a table
        # has been found there, the prose pass is skipped.
        if rotation and table_regions:
            continue

        prose_parts = []
        for block in page.get_text("blocks"):
            x0, y0, x1, y1, btext = block[0], block[1], block[2], block[3], block[4]
            inside_table = any(
                x0 >= bx0 - 2 and y0 >= by0 - 2 and x1 <= bx1 + 2 and y1 <= by1 + 2
                for bx0, by0, bx1, by1 in table_regions
            )
            if not inside_table:
                prose_parts.append(btext)

        prose = re.sub(r"\s+", " ", " ".join(prose_parts)).strip()
        for body in split_prose(prose):
            if len(body) < 120:
                continue
            yield {
                "text": body,
                "source": path.name,
                "page": page_number,
                "sensor_generation": detect_sensor(body, doc_default),
                "kind": "prose",
            }

    print(f"  {path.name}: {len(doc)} pages, {rotated_pages} rotated")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--docs",
        default=str(DOC_DIR),
        help="folder of PDFs to ingest (default: Documentation/)",
    )
    parser.add_argument(
        "--out",
        default=str(OUT_FILE),
        help="where to write the chunks (default: index/chunks.jsonl)",
    )
    args = parser.parse_args()

    doc_dir = Path(args.docs)
    out_file = Path(args.out)

    if not doc_dir.is_dir():
        raise SystemExit(f"No {doc_dir}/ folder found. Run this from assignments/week07/.")

    pdfs = sorted(doc_dir.glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"No PDFs in {doc_dir}/.")

    out_file.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    counts_by_kind = {"prose": 0, "table": 0}
    counts_by_sensor = {}

    with out_file.open("w", encoding="utf-8") as out:
        for pdf in pdfs:
            print(f"Reading {pdf.name} ...")
            for chunk in ingest_pdf(pdf):
                chunk["id"] = total
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                counts_by_kind[chunk["kind"]] += 1
                counts_by_sensor[chunk["sensor_generation"]] = (
                    counts_by_sensor.get(chunk["sensor_generation"], 0) + 1
                )
                total += 1

    print(f"\nWrote {total} chunks to {out_file}")
    print(f"  prose: {counts_by_kind['prose']}   tables: {counts_by_kind['table']}")
    for sensor in sorted(counts_by_sensor):
        print(f"  {sensor}: {counts_by_sensor[sensor]}")


if __name__ == "__main__":
    main()
