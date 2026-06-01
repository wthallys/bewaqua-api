from datetime import date

from fastapi import APIRouter, HTTPException

from app.db import repository as repo

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/")
def list_reports():
    """List all imported reports, newest first."""
    reports = repo.list_reports()
    return {"total": len(reports), "reports": reports}


@router.get("/latest")
def latest_report():
    """Return the most recent report with all collection points."""
    report = repo.get_latest_report()
    if not report:
        raise HTTPException(status_code=404, detail="No reports found in the database.")
    return report


@router.get("/{collected_at}")
def report_by_date(collected_at: date):
    """
    Return a specific report by collection date.
    Date format: YYYY-MM-DD (e.g. 2026-02-24)
    """
    report = repo.get_report_by_date(collected_at)
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"No report found for date {collected_at}.",
        )
    return report
