"""
Scheduler — orchestrates the full weekly update cycle:
  1. Scrape IMA-AL website → download new PDFs
  2. Parse each new PDF → extract structured data
  3. Import data into PostgreSQL

Can be triggered manually (run_update) or scheduled weekly (schedule_weekly).
"""

import time
from datetime import datetime
from pathlib import Path

import schedule

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.connection import initialize_schema
from app.db.repository import (
    insert_report, upsert_beach_point, insert_measurement,
    list_reports,
)
from app.parser.pdf_parser import parse_report
from app.scraper.scraper import run_scraper

logger = get_logger(__name__)


def _already_imported(collected_at) -> bool:
    """Check if a report for the given date is already in the database."""
    existing = {r["collected_at"] for r in list_reports()}
    return collected_at in existing


def import_pdf(pdf_path: Path) -> bool:
    """
    Parse a PDF and import its data into the database.

    Returns:
        True if imported successfully, False if already existed or invalid.
    """
    logger.info("Parsing: %s", pdf_path.name)

    try:
        data = parse_report(str(pdf_path), page=settings.pdf_page)
    except Exception as exc:
        logger.error("Failed to parse %s: %s", pdf_path.name, exc)
        return False

    if not data.get("collected_at"):
        logger.warning("No collection date found in %s — skipping", pdf_path.name)
        return False

    if _already_imported(data["collected_at"]):
        logger.info("Already imported: %s — skipping", data["collected_at"])
        return False

    summary = data["summary"]
    report_id = insert_report({
        "reab":          data["reab"],
        "collected_at":  data["collected_at"],
        "responsible":   data["responsible"],
        "source_file":   data["source_file"],
        "total_points":  data["total_points"],
        "suitable":      summary["suitable"],
        "unsuitable":    summary["unsuitable"],
        "rainy_points":  summary["rainy_points"],
        "avg_temp":      summary["avg_temp"],
        "max_temp":      summary["max_temp"],
        "min_temp":      summary["min_temp"],
    })

    if report_id is None:
        return False

    for point in data["points"]:
        upsert_beach_point({
            "number":     point["number"],
            "beach_name": point["beach_name"],
            "address":    point["address"],
            "lat":        point["lat"],
            "lon":        point["lon"],
        })

        insert_measurement({
            "report_id":     report_id,
            "point_number":  point["number"],
            "collected_at":  data["collected_at"],
            "rainy":         point["rainy"],
            "temperature":   point["temperature"],
            "collected_time": point["time"],
            "category":      point["category"],
        })

    logger.info(
        "Imported %s: %d points (%d suitable, %d unsuitable)",
        data["collected_at"],
        data["total_points"],
        summary["suitable"],
        summary["unsuitable"],
    )
    return True


def run_update() -> dict:
    """
    Execute the full update cycle:
      1. Download new PDFs from IMA-AL
      2. Parse and import each new PDF into the database

    Returns a stats dict.
    """
    started_at = datetime.now()
    logger.info("=" * 55)
    logger.info("Update cycle started — %s", started_at.strftime("%Y-%m-%d %H:%M"))
    logger.info("=" * 55)

    # Step 1: Scrape
    logger.info("[1/2] Fetching new PDFs from IMA-AL...")
    scrape_stats = run_scraper(dest_dir=settings.pdfs_dir, limit=50)
    logger.info(
        "      Downloaded: %d | Skipped: %d | Errors: %d",
        scrape_stats["downloaded"],
        scrape_stats["skipped"],
        scrape_stats["errors"],
    )

    # Step 2: Parse + import
    pdfs = sorted(settings.pdfs_dir.glob("*.pdf"))
    logger.info("[2/2] Importing %d PDFs into the database...", len(pdfs))

    imported = skipped = errors = 0
    for pdf in pdfs:
        try:
            ok = import_pdf(pdf)
            if ok:
                imported += 1
            else:
                skipped += 1
        except Exception as exc:
            logger.error("Unexpected error importing %s: %s", pdf.name, exc)
            errors += 1

    elapsed = (datetime.now() - started_at).total_seconds()
    stats   = {
        "started_at":  started_at.isoformat(),
        "elapsed_sec": round(elapsed, 1),
        "downloaded":  scrape_stats["downloaded"],
        "imported":    imported,
        "skipped":     skipped,
        "errors":      errors,
    }

    logger.info("=" * 55)
    logger.info("Cycle complete in %.1fs", elapsed)
    logger.info("  Downloaded : %d", scrape_stats["downloaded"])
    logger.info("  Imported   : %d", imported)
    logger.info("  Skipped    : %d (already in DB)", skipped)
    logger.info("  Errors     : %d", errors)
    logger.info("=" * 55)

    return stats


def schedule_weekly() -> None:
    """
    Start the scheduler: runs update_cycle every Friday at 18:00
    and Saturday at 08:00 as a fallback.
    Blocks indefinitely — run in a dedicated process or thread.
    """
    initialize_schema()
    run_update()   # run immediately on startup

    schedule.every().friday.at("18:00").do(run_update)
    schedule.every().saturday.at("08:00").do(run_update)

    logger.info("Scheduler active: Fridays 18:00, Saturdays 08:00")
    logger.info("Press Ctrl+C to stop")

    while True:
        schedule.run_pending()
        time.sleep(60)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    setup_logging()
    initialize_schema()

    ap = argparse.ArgumentParser(description="Bewaqua — Scheduler")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--now",      action="store_true", help="Run update once and exit")
    group.add_argument("--schedule", action="store_true", help="Run now and keep scheduled")
    args = ap.parse_args()

    if args.now:
        run_update()
    else:
        schedule_weekly()
