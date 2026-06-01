import re
from dataclasses import dataclass
from urllib.parse import urlparse

# Matches: REAB-08-2026.pdf, REAB.-02-2026.pdf, REAB-49-2025.pdf
REAB_FILENAME_RE = re.compile(r"REAB[.\-]+\d+[\-]\d{4}\.pdf", re.IGNORECASE)


@dataclass
class ReportFile:
    """Represents a report PDF found on the IMA-AL website."""

    title: str
    url: str

    @property
    def filename(self) -> str:
        """
        Generate a clean, standardised filename.
        Priority:
          1. Date extracted from title: '24/02/2026' → 'REAB_2026-02-24.pdf'
          2. Original filename from URL (already readable: 'REAB-08-2026.pdf')
          3. Fallback hash
        """
        date_match = re.search(r"(\d{2})/(\d{2})/(\d{4})", self.title)
        if date_match:
            d, m, y = date_match.groups()
            return f"REAB_{y}-{m}-{d}.pdf"

        url_filename = urlparse(self.url).path.split("/")[-1]
        if url_filename.lower().endswith(".pdf"):
            return url_filename

        return f"REAB_{hash(self.url) & 0xFFFFFF:06x}.pdf"

    @property
    def is_beach_report(self) -> bool:
        """True if this file matches the REAB naming pattern (not other IMA docs)."""
        filename = urlparse(self.url).path.split("/")[-1]
        return bool(REAB_FILENAME_RE.search(filename))
