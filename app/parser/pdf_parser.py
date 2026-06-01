"""
PDF Parser — reads an IMA-AL balneability report and returns structured data.

The IMA-AL PDF has a complex layout where each collection point is fragmented
across 2–4 table rows due to merged cells. The row grouper reconstructs
each point from its fragments before parsing.
"""

import re
from pathlib import Path
from typing import Optional

from app.core.logging import get_logger
from app.parser.extractors import (
    COL_POINT, COL_LOCATION, COL_RAINY, COL_TEMP, COL_TIME, COL_CATEGORY,
    get_cell, is_point_number,
    parse_temperature, parse_time, parse_rainy, parse_category,
    extract_beach_name, extract_address, extract_coordinates, extract_metadata,
)

try:
    import pdfplumber
except ImportError as e:
    raise ImportError("pdfplumber is required: pip install pdfplumber") from e

logger = get_logger(__name__)


# ── Row grouper ───────────────────────────────────────────────────────────────

def _group_rows(table: list) -> list[dict]:
    """
    Reconstruct complete point records from fragmented PDF table rows.

    Strategy:
    - A row starting with 'Praia...' or 'Rio...' in column 3 begins a new point
    - Subsequent rows without a beach name extend the current record
      (coordinate overflow, additional address fragments)
    - Stops at 'CRITÉRIOS' section header
    """
    groups: list[dict] = []
    current: Optional[dict] = None

    for row in table:
        point_cell    = get_cell(row, COL_POINT)
        location_cell = get_cell(row, COL_LOCATION)
        rainy_cell    = get_cell(row, COL_RAINY)
        temp_cell     = get_cell(row, COL_TEMP)
        time_cell     = get_cell(row, COL_TIME)
        category_cell = get_cell(row, COL_CATEGORY)

        is_number       = is_point_number(point_cell)
        is_beach_start  = (
            bool(location_cell)
            and re.match(r"^(Praia|Rio)\s", location_cell, re.IGNORECASE)
            and "PRAIAS DE" not in location_cell
        )
        is_criteria     = location_cell.startswith("CRITÉRIOS") if location_cell else False

        if is_criteria:
            break

        if is_beach_start:
            if current:
                groups.append(current)
            current = {
                "number_raw":   point_cell if is_number else "",
                "location_parts": [location_cell],
                "rainy_raw":    rainy_cell,
                "temp_raw":     temp_cell,
                "time_raw":     time_cell,
                "category_raw": category_cell,
            }

        elif is_number and current is not None:
            # Number appears on its own row — fill in missing fields
            if not current["number_raw"]:
                current["number_raw"] = point_cell
            for field, value in (
                ("time_raw",     time_cell),
                ("category_raw", category_cell),
                ("temp_raw",     temp_cell),
                ("rainy_raw",    rainy_cell),
            ):
                if value and not current[field]:
                    current[field] = value

        elif current is not None:
            # Continuation row — append location fragment and fill missing fields
            if location_cell and not location_cell.startswith("PRAIAS"):
                current["location_parts"].append(location_cell)
            for field, value in (
                ("time_raw",     time_cell),
                ("category_raw", category_cell),
                ("temp_raw",     temp_cell),
                ("rainy_raw",    rainy_cell),
            ):
                if value and not current[field]:
                    current[field] = value

    if current:
        groups.append(current)

    return groups


# ── Public API ────────────────────────────────────────────────────────────────

def parse_report(pdf_path: str, page: int = 3) -> dict:
    """
    Parse an IMA-AL balneability PDF and return structured data.

    Args:
        pdf_path : Path to the PDF file.
        page     : 1-indexed page number containing the data table (default: 3).
                   If the PDF has fewer pages, the last page is used.

    Returns:
        {
            "collected_at":  date | None,
            "reab":          str | None,
            "responsible":   str | None,
            "source_file":   str,
            "total_points":  int,
            "summary": {
                "suitable":     int,
                "unsuitable":   int,
                "rainy_points": int,
                "avg_temp":     float | None,
                "max_temp":     float | None,
                "min_temp":     float | None,
            },
            "points": [...],
            "parse_errors": [...],
        }
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    points: list[dict]       = []
    parse_errors: list[dict] = []

    with pdfplumber.open(pdf_path) as pdf:
        page_idx = min(page - 1, len(pdf.pages) - 1)
        pdf_page = pdf.pages[page_idx]

        raw_text = pdf_page.extract_text() or ""
        metadata = extract_metadata(raw_text)

        tables = pdf_page.extract_tables()
        if not tables:
            raise ValueError(f"No table found on page {page} of {pdf_path.name}")

        table  = max(tables, key=len)
        groups = _group_rows(table)

        for group in groups:
            try:
                number_raw = group["number_raw"].strip()
                if not number_raw.isdigit():
                    continue

                location = re.sub(
                    r"\s{2,}", " ", " ".join(group["location_parts"])
                ).strip()

                coords   = extract_coordinates(location)
                category = parse_category(group["category_raw"])

                points.append({
                    "number":      int(number_raw),
                    "beach_name":  extract_beach_name(location),
                    "address":     extract_address(location),
                    "location":    location,
                    "rainy":       parse_rainy(group["rainy_raw"]),
                    "temperature": parse_temperature(group["temp_raw"]),
                    "time":        parse_time(group["time_raw"]),
                    "category":    category,
                    "lat":         coords["lat"] if coords else None,
                    "lon":         coords["lon"] if coords else None,
                })

            except Exception as exc:
                parse_errors.append({"group": group, "error": str(exc)})
                logger.warning("Failed to parse group: %s — %s", group, exc)

    temps = [p["temperature"] for p in points if p["temperature"] is not None]

    return {
        "collected_at":  metadata.get("collected_at"),
        "reab":          metadata.get("reab"),
        "responsible":   metadata.get("responsible"),
        "source_file":   pdf_path.name,
        "page_read":     page_idx + 1,
        "total_points":  len(points),
        "summary": {
            "suitable":     sum(1 for p in points if p["category"] == "suitable"),
            "unsuitable":   sum(1 for p in points if p["category"] == "unsuitable"),
            "rainy_points": sum(1 for p in points if p["rainy"]),
            "avg_temp":     round(sum(temps) / len(temps), 1) if temps else None,
            "max_temp":     max(temps) if temps else None,
            "min_temp":     min(temps) if temps else None,
        },
        "points":        points,
        "parse_errors":  parse_errors,
    }
