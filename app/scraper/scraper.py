"""
Scraper — fetches available PDF reports from the IMA-AL website.

The site loads document links dynamically via JavaScript, so Playwright
(headless Chromium) is used to render the page before extracting links.
"""

import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.logging import get_logger
from app.scraper.models import ReportFile

logger = get_logger(__name__)

BASE_URL = "https://www2.ima.al.gov.br"
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


# ── Link discovery ────────────────────────────────────────────────────────────

def fetch_report_list(limit: int = 50) -> list[ReportFile]:
    """
    Scrape the IMA-AL page and return all available beach report PDFs.
    Uses Playwright to handle JavaScript-rendered content.

    Args:
        limit: Maximum number of reports to return.

    Raises:
        RuntimeError: If Playwright is not installed or the page fails to load.
    """
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError as e:
        raise RuntimeError(
            "Playwright is required: pip install playwright && playwright install chromium"
        ) from e

    logger.info("Loading %s", settings.ima_url)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page    = browser.new_context(
            user_agent=REQUEST_HEADERS["User-Agent"],
            locale="pt-BR",
        ).new_page()

        try:
            page.goto(settings.ima_url, wait_until="networkidle", timeout=30_000)

            # Wait for the JS loader ("Listando documentos...") to finish
            try:
                page.wait_for_function(
                    "() => !document.body.innerText.includes('Listando documentos')",
                    timeout=10_000,
                )
            except PWTimeout:
                logger.warning("JS loader timeout — using current HTML state")

            page.wait_for_timeout(1_500)
            html = page.content()

        except Exception as exc:
            browser.close()
            raise RuntimeError(f"Failed to load IMA-AL page: {exc}") from exc

        browser.close()

    reports = _extract_links(html, limit)
    logger.info("Found %d beach report PDFs", len(reports))
    return reports


def _extract_links(html: str, limit: int) -> list[ReportFile]:
    """Parse rendered HTML and extract ReportFile objects."""
    soup    = BeautifulSoup(html, "html.parser")
    reports = []
    seen    = set()

    for a in soup.find_all("a", href=True):
        href  = a["href"].strip()
        title = a.get_text(strip=True)

        if not href.lower().endswith(".pdf"):
            continue

        # Ensure absolute URL
        if href.startswith("/"):
            href = BASE_URL + href

        report = ReportFile(title=title, url=href)

        if not report.is_beach_report or href in seen:
            continue

        seen.add(href)
        reports.append(report)

        if len(reports) >= limit:
            break

    return reports


# ── Downloader ────────────────────────────────────────────────────────────────

def download_pdf(report: ReportFile, dest_dir: Path, force: bool = False) -> bool:
    """
    Download a PDF to dest_dir.

    Args:
        report:   The report to download.
        dest_dir: Destination directory (created if it doesn't exist).
        force:    Re-download even if the file already exists.

    Returns:
        True if downloaded, False if skipped (already exists).

    Raises:
        requests.HTTPError: On non-2xx response.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / report.filename

    if dest.exists() and not force:
        logger.info("Already exists — skipping: %s", report.filename)
        return False

    logger.info("Downloading: %s", report.filename)
    response = requests.get(
        report.url,
        headers=REQUEST_HEADERS,
        timeout=60,
        stream=True,
    )
    response.raise_for_status()

    size = 0
    with open(dest, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
            size += len(chunk)

    logger.info("Saved %.1f KB → %s", size / 1024, dest.name)
    return True


# ── Orchestrator ──────────────────────────────────────────────────────────────

def run_scraper(
    dest_dir: Path,
    limit: int = 50,
    force: bool = False,
    delay: float = 0.5,
) -> dict:
    """
    Fetch the report list and download new PDFs.

    Args:
        dest_dir : Directory to save PDFs.
        limit    : Maximum reports to process.
        force    : Re-download existing files.
        delay    : Seconds to wait between downloads (be polite to the server).

    Returns:
        {"downloaded": int, "skipped": int, "errors": int, "reports": [...]}
    """
    reports    = fetch_report_list(limit)
    downloaded = skipped = errors = 0

    for report in reports:
        try:
            ok = download_pdf(report, dest_dir, force=force)
            if ok:
                downloaded += 1
            else:
                skipped += 1
        except Exception as exc:
            logger.error("Failed to download %s: %s", report.filename, exc)
            errors += 1
        time.sleep(delay)

    return {
        "downloaded": downloaded,
        "skipped":    skipped,
        "errors":     errors,
        "reports":    [{"title": r.title, "url": r.url, "filename": r.filename}
                       for r in reports],
    }
