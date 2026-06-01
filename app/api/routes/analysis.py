from datetime import date

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from fastapi.responses import JSONResponse

from app.db import repository as repo

router = APIRouter(tags=["Analysis"])

_update_running = False   # simple in-process flag


@router.get("/ranking", tags=["Analysis"])
def unsuitability_ranking(
    limit: int = Query(default=20, ge=1, le=50),
):
    """
    Rank beach points by percentage of unsuitable weeks.
    Higher = more consistently problematic beach.
    """
    ranking = repo.get_unsuitability_ranking()
    return {"total": len(ranking), "ranking": ranking[:limit]}


@router.get("/compare", tags=["Analysis"])
def compare(
    before: date = Query(..., description="Earlier date (YYYY-MM-DD)"),
    after:  date = Query(..., description="Later date (YYYY-MM-DD)"),
):
    """
    Compare two reports and return what changed per point.
    Useful for 'vs last week' summaries.
    """
    if before == after:
        raise HTTPException(status_code=400, detail="'before' and 'after' must be different dates.")

    diff = repo.compare_reports(before, after)

    improved   = [d for d in diff if d["change"] == "improved"]
    worsened   = [d for d in diff if d["change"] == "worsened"]
    unchanged  = [d for d in diff if d["change"] == "unchanged"]

    return {
        "before":  before,
        "after":   after,
        "summary": {
            "improved":  len(improved),
            "worsened":  len(worsened),
            "unchanged": len(unchanged),
        },
        "improved":  improved,
        "worsened":  worsened,
        "unchanged": unchanged,
    }


@router.post("/update", tags=["Admin"])
def trigger_update(background_tasks: BackgroundTasks):
    """
    Manually trigger the full update cycle (scrape → parse → import).
    Runs in the background; returns immediately.
    """
    global _update_running

    if _update_running:
        return JSONResponse(
            status_code=409,
            content={"detail": "An update is already running. Please wait."},
        )

    def _run():
        global _update_running
        _update_running = True
        try:
            from app.scheduler.scheduler import run_update
            run_update()
        finally:
            _update_running = False

    background_tasks.add_task(_run)
    return {
        "status":  "started",
        "message": "Update running in background. Check /reports/latest in a few moments.",
    }


@router.get("/update/status", tags=["Admin"])
def update_status():
    """Check whether an update cycle is currently running."""
    return {"running": _update_running}
