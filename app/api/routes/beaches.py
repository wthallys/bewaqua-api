from fastapi import APIRouter, HTTPException, Query

from app.db import repository as repo

router = APIRouter(prefix="/beaches", tags=["Beaches"])


@router.get("/")
def list_beaches():
    """List all active beach points with their latest measurement."""
    points = repo.list_beach_points()
    return {"total": len(points), "points": points}


@router.get("/{number}/history")
def beach_history(
    number: int,
    limit: int = Query(default=16, ge=1, le=52, description="Number of weeks (1–52)"),
):
    """
    Return the measurement history for a specific beach point, newest first.
    Useful for rendering the weekly evolution chart.
    """
    history = repo.get_point_history(number, limit=limit)
    if not history:
        raise HTTPException(
            status_code=404,
            detail=f"No measurements found for point {number}.",
        )
    return {
        "point":      number,
        "beach_name": history[0]["beach_name"],
        "total":      len(history),
        "history":    history,
    }


@router.get("/{number}/trend")
def beach_trend(
    number: int,
    weeks: int = Query(default=5, ge=2, le=16, description="Window for trend analysis"),
):
    """
    Analyse recent trend for a beach point.
    Returns: improved | worsened | stable | insufficient_data
    """
    history = repo.get_point_history(number, limit=weeks)
    if not history:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for point {number}.",
        )

    trend = "stable"
    if len(history) >= 2:
        current  = history[0]["category"]
        previous = history[1]["category"]
        if current == "suitable" and previous == "unsuitable":
            trend = "improved"
        elif current == "unsuitable" and previous == "suitable":
            trend = "worsened"

    suitable = sum(1 for h in history if h["category"] == "suitable")

    return {
        "point":            number,
        "beach_name":       history[0]["beach_name"],
        "trend":            trend,
        "latest_category":  history[0]["category"],
        "suitable_recent":  suitable,
        "unsuitable_recent": len(history) - suitable,
        "weeks_analysed":   len(history),
    }
