"""
Low-level extraction helpers used by the PDF parser.
Pure functions — no side effects, easy to unit test.
"""

import re
from datetime import datetime
from typing import Optional

# ── Column indexes in the real IMA-AL PDF layout (18 merged columns) ─────────
COL_POINT    = 0
COL_LOCATION = 3
COL_RAINY    = 6
COL_TEMP     = 10
COL_TIME     = 14
COL_CATEGORY = 17

# ── Regex patterns ────────────────────────────────────────────────────────────
COORD_RE = re.compile(
    r"-?\d{1,3}[°º]\d{1,2}['\u2019]\d{1,2}[,.]?\d*[\"'\u201d]\s*[NS]"
    r"[;,]\s*"
    r"\d{1,3}[°º]\d{1,2}['\u2019]\d{1,2}[,.]?\d*[\"'\u201d]{1,2}\s*[EW]",
    re.IGNORECASE,
)

COORD_FRAGMENT_RE = re.compile(
    r"\d{3}[°º]\d{2}['\u2019]\d{2}[,.]?\d*[\"'\u201d]{1,2}\s*[EWew]"
)

DATE_RE = re.compile(
    r"DATA\s+DE\s+COLETA[:\s]*([\d]{2}/[\d]{2}[/]+[\d]{4})",
    re.IGNORECASE,
)

REAB_RE = re.compile(r"REAB\s+N[ºo°]/ANO[:\s]*(\d+/\d+)", re.IGNORECASE)


# ── Cell helpers ──────────────────────────────────────────────────────────────

def get_cell(row: list, idx: int) -> str:
    """Return cell content as a clean single-line string."""
    try:
        val = row[idx]
        return "" if val is None else " ".join(str(val).split())
    except IndexError:
        return ""


def is_point_number(s: str) -> bool:
    """True if s is a valid collection point number (integer 1–999)."""
    s = s.strip()
    return s.isdigit() and 1 <= int(s) <= 999


# ── Field parsers ─────────────────────────────────────────────────────────────

def parse_temperature(raw: str) -> Optional[float]:
    """'29,7' or '29.7' → 29.7. Returns None if out of plausible range."""
    try:
        val = float(raw.replace(",", ".").strip())
        return val if 10.0 <= val <= 50.0 else None
    except ValueError:
        return None


def parse_time(raw: str) -> str:
    """'07:25h' → '07:25'"""
    return raw.replace("h", "").strip()


def parse_rainy(raw: str) -> bool:
    """'Sim' / 'Não' → True / False"""
    return raw.strip().lower() in ("sim", "s", "yes", "true", "1")


def parse_category(raw: str) -> str:
    """
    'Própria' → 'suitable'
    'Imprópria' → 'unsuitable'
    """
    norm = raw.strip().lower()
    if "impr" in norm:
        return "unsuitable"
    if "pr" in norm:
        return "suitable"
    return "unknown"


def clean_date(raw: str) -> str:
    """'24/02//2026' → '24/02/2026'"""
    return re.sub(r"/+", "/", raw).strip("/").strip()


# ── Location parsers ──────────────────────────────────────────────────────────

def extract_beach_name(location: str) -> str:
    """
    'Praia da Pajuçara/Av. Dr Antônio Gouveia...' → 'Praia da Pajuçara'
    """
    if not location:
        return ""
    name = location.split("/")[0].strip()
    return COORD_RE.sub("", name).strip(" -,")


def extract_address(location: str) -> str:
    """Remove beach name and coordinates, return only the street address."""
    if not location:
        return ""
    without_coords = COORD_RE.sub("", location).strip(" -,\n")
    without_coords = COORD_FRAGMENT_RE.sub("", without_coords).strip(" -,;")
    if "/" in without_coords:
        without_coords = without_coords.split("/", 1)[1].strip()
    return " ".join(without_coords.split()).strip(" -,")


def extract_coordinates(location: str) -> Optional[dict]:
    """
    Extract decimal coordinates from a DMS string.
    Returns {'lat': float, 'lon': float} or None.
    """
    match = COORD_RE.search(location)
    if not match:
        return None

    raw = match.group()
    parts = re.split(r"[;,]\s*(?=\d{3})", raw)
    if len(parts) != 2:
        parts = raw.split(";")
    if len(parts) != 2:
        return None

    def dms_to_decimal(s: str) -> Optional[float]:
        s = s.strip()
        m = re.match(
            r"(-?\d+)[°º](\d+)['\u2019](\d+[.,]?\d*)[\"'\u201d]{1,2}\s*([NSEWnsew])?",
            s,
        )
        if not m:
            return None
        deg, minutes, seconds, direction = m.groups()
        decimal = (
            float(deg)
            + float(minutes) / 60
            + float(seconds.replace(",", ".")) / 3600
        )
        if direction and direction.upper() in ("S", "W"):
            decimal = -decimal
        return round(decimal, 7)

    lat = dms_to_decimal(parts[0])
    lon = dms_to_decimal(parts[1])
    if lat is None or lon is None:
        return None

    return {"lat": lat, "lon": lon}


# ── Report metadata ───────────────────────────────────────────────────────────

def extract_metadata(text: str) -> dict:
    """Extract collection date, REAB number and responsible from raw page text."""
    meta: dict = {}

    date_match = DATE_RE.search(text)
    if date_match:
        raw_date = clean_date(date_match.group(1))
        try:
            dt = datetime.strptime(raw_date, "%d/%m/%Y")
            meta["collected_at"] = dt.date()
        except ValueError:
            pass

    reab_match = REAB_RE.search(text)
    if reab_match:
        meta["reab"] = reab_match.group(1).strip()

    resp_match = re.search(
        r"RESPONS[ÁA]VEL PELA COLETA[:\s]+(.+?)(?:\n|$)", text, re.IGNORECASE
    )
    if resp_match:
        meta["responsible"] = " ".join(resp_match.group(1).split())

    return meta
