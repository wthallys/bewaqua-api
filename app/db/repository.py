"""
Repository — all database queries in one place.
No SQL outside this module.
"""

from datetime import date, datetime
from typing import Optional

from app.db.connection import db_cursor
from app.core.logging import get_logger

logger = get_logger(__name__)


# ── Reports ───────────────────────────────────────────────────────────────────

def insert_report(data: dict) -> Optional[int]:
    """
    Insert a weekly report. Skips silently if the date already exists.
    Returns the new report id, or None if it was a duplicate.
    """
    with db_cursor() as cur:
        cur.execute(
            "SELECT id FROM reports WHERE collected_at = %s",
            (data["collected_at"],),
        )
        if cur.fetchone():
            logger.info("Report %s already imported — skipping", data["collected_at"])
            return None

        cur.execute(
            """
            INSERT INTO reports
                (reab, collected_at, responsible, source_file,
                 total_points, suitable, unsuitable, rainy_points,
                 avg_temp, max_temp, min_temp)
            VALUES
                (%(reab)s, %(collected_at)s, %(responsible)s, %(source_file)s,
                 %(total_points)s, %(suitable)s, %(unsuitable)s, %(rainy_points)s,
                 %(avg_temp)s, %(max_temp)s, %(min_temp)s)
            RETURNING id
            """,
            data,
        )
        row = cur.fetchone()
        return row["id"] if row else None


def upsert_beach_point(data: dict) -> None:
    """Insert or update a beach point (number is the primary key)."""
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO beach_points (number, beach_name, address, lat, lon)
            VALUES (%(number)s, %(beach_name)s, %(address)s, %(lat)s, %(lon)s)
            ON CONFLICT (number) DO UPDATE SET
                beach_name = EXCLUDED.beach_name,
                address    = EXCLUDED.address,
                lat        = COALESCE(EXCLUDED.lat, beach_points.lat),
                lon        = COALESCE(EXCLUDED.lon, beach_points.lon)
            """,
            data,
        )


def insert_measurement(data: dict) -> None:
    """Insert a single measurement. Ignores duplicates."""
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO measurements
                (report_id, point_number, collected_at,
                 rainy, temperature, collected_time, category)
            VALUES
                (%(report_id)s, %(point_number)s, %(collected_at)s,
                 %(rainy)s, %(temperature)s, %(collected_time)s, %(category)s)
            ON CONFLICT (report_id, point_number) DO NOTHING
            """,
            data,
        )


def get_latest_report() -> Optional[dict]:
    """Return the most recent report with all its measurements."""
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM reports ORDER BY collected_at DESC LIMIT 1"
        )
        report = cur.fetchone()
        if not report:
            return None

        report = dict(report)
        cur.execute(
            """
            SELECT m.*, p.beach_name, p.address, p.lat, p.lon
            FROM measurements m
            JOIN beach_points p ON p.number = m.point_number
            WHERE m.report_id = %s
            ORDER BY m.point_number
            """,
            (report["id"],),
        )
        report["points"] = [dict(r) for r in cur.fetchall()]
        return report


def get_report_by_date(collected_at: date) -> Optional[dict]:
    """Return a specific report by collection date."""
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM reports WHERE collected_at = %s",
            (collected_at,),
        )
        report = cur.fetchone()
        if not report:
            return None

        report = dict(report)
        cur.execute(
            """
            SELECT m.*, p.beach_name, p.address, p.lat, p.lon
            FROM measurements m
            JOIN beach_points p ON p.number = m.point_number
            WHERE m.report_id = %s
            ORDER BY m.point_number
            """,
            (report["id"],),
        )
        report["points"] = [dict(r) for r in cur.fetchall()]
        return report


def list_reports() -> list[dict]:
    """List all reports ordered by most recent first."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, reab, collected_at, total_points,
                   suitable, unsuitable, rainy_points,
                   avg_temp, max_temp, min_temp, imported_at
            FROM reports
            ORDER BY collected_at DESC
            """
        )
        return [dict(r) for r in cur.fetchall()]


# ── Beach points ──────────────────────────────────────────────────────────────

def list_beach_points() -> list[dict]:
    """List all active beach points with their latest measurement."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT
                p.number, p.beach_name, p.address, p.lat, p.lon,
                m.category        AS latest_category,
                m.collected_at    AS latest_date,
                m.temperature     AS latest_temperature
            FROM beach_points p
            LEFT JOIN measurements m ON m.point_number = p.number
                AND m.collected_at = (
                    SELECT MAX(collected_at) FROM measurements
                    WHERE point_number = p.number
                )
            WHERE p.active = TRUE
            ORDER BY p.number
            """
        )
        return [dict(r) for r in cur.fetchall()]


def get_point_history(point_number: int, limit: int = 16) -> list[dict]:
    """Return measurement history for a specific point, newest first."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT
                m.collected_at, r.reab, m.category,
                m.temperature, m.rainy, m.collected_time,
                p.beach_name
            FROM measurements m
            JOIN reports      r ON r.id = m.report_id
            JOIN beach_points p ON p.number = m.point_number
            WHERE m.point_number = %s
            ORDER BY m.collected_at DESC
            LIMIT %s
            """,
            (point_number, limit),
        )
        return [dict(r) for r in cur.fetchall()]


# ── Analysis ──────────────────────────────────────────────────────────────────

def get_unsuitability_ranking() -> list[dict]:
    """
    Rank beach points by percentage of unsuitable weeks.
    Higher percentage = more consistently problematic.
    """
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT
                p.number,
                p.beach_name,
                p.address,
                COUNT(*)                                                      AS total_weeks,
                SUM(CASE WHEN m.category = 'unsuitable' THEN 1 ELSE 0 END)   AS unsuitable_weeks,
                ROUND(
                    100.0
                    * SUM(CASE WHEN m.category = 'unsuitable' THEN 1 ELSE 0 END)
                    / COUNT(*),
                    1
                )                                                             AS pct_unsuitable,
                ROUND(AVG(m.temperature), 1)                                  AS avg_temperature
            FROM measurements m
            JOIN beach_points p ON p.number = m.point_number
            GROUP BY p.number, p.beach_name, p.address
            ORDER BY pct_unsuitable DESC, unsuitable_weeks DESC
            """
        )
        return [dict(r) for r in cur.fetchall()]


def compare_reports(date_before: date, date_after: date) -> list[dict]:
    """
    Compare two reports point by point.
    Returns each point with its category in both dates and whether it changed.
    """
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT
                p.number,
                p.beach_name,
                m1.category  AS category_before,
                m2.category  AS category_after,
                CASE
                    WHEN m1.category = 'unsuitable' AND m2.category = 'suitable'   THEN 'improved'
                    WHEN m1.category = 'suitable'   AND m2.category = 'unsuitable' THEN 'worsened'
                    ELSE 'unchanged'
                END          AS change
            FROM beach_points p
            LEFT JOIN measurements m1
                ON m1.point_number = p.number AND m1.collected_at = %s
            LEFT JOIN measurements m2
                ON m2.point_number = p.number AND m2.collected_at = %s
            ORDER BY p.number
            """,
            (date_before, date_after),
        )
        return [dict(r) for r in cur.fetchall()]


# ── Status ────────────────────────────────────────────────────────────────────

def get_db_status() -> dict:
    """Return a summary of database contents."""
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM reports")
        total_reports = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM beach_points")
        total_points = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM measurements")
        total_measurements = cur.fetchone()["n"]

        cur.execute(
            "SELECT collected_at, reab FROM reports ORDER BY collected_at DESC LIMIT 1"
        )
        latest = cur.fetchone()

        cur.execute(
            "SELECT collected_at FROM reports ORDER BY collected_at ASC LIMIT 1"
        )
        oldest = cur.fetchone()

    return {
        "total_reports":      total_reports,
        "total_points":       total_points,
        "total_measurements": total_measurements,
        "latest_report":      dict(latest) if latest else None,
        "oldest_report":      dict(oldest) if oldest else None,
    }
