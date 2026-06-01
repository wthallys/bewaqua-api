"""
API endpoint tests using FastAPI TestClient + mocked repository.
No real database is needed — all repo calls are mocked.
"""

from datetime import date
from unittest.mock import patch

import pytest


# ── / (root) ─────────────────────────────────────────────────────────────────

class TestRoot:
    MOCK_STATUS = {
        "total_reports": 16, "total_points": 20, "total_measurements": 320,
        "latest_report": {"collected_at": date(2026, 2, 24), "reab": "08/2026"},
        "oldest_report": {"collected_at": date(2025, 11, 10)},
    }

    def test_returns_200(self, client):
        # repo is imported locally inside root(), so patch it at the source
        with patch("app.db.repository.get_db_status", return_value=self.MOCK_STATUS):
            r = client.get("/")
        assert r.status_code == 200

    def test_contains_api_name(self, client):
        with patch("app.db.repository.get_db_status", return_value=self.MOCK_STATUS):
            r = client.get("/")
        assert r.json()["api"] == "Bewaqua"


# ── /reports ──────────────────────────────────────────────────────────────────

class TestReports:
    MOCK_REPORTS = [
        {"id": 1, "reab": "08/2026", "collected_at": date(2026, 2, 24),
         "total_points": 20, "suitable": 10, "unsuitable": 10},
    ]

    def test_list_reports(self, client):
        with patch("app.api.routes.reports.repo.list_reports", return_value=self.MOCK_REPORTS):
            r = client.get("/reports/")
        assert r.status_code == 200
        assert r.json()["total"] == 1

    def test_latest_report_found(self, client):
        mock = {**self.MOCK_REPORTS[0], "points": []}
        with patch("app.api.routes.reports.repo.get_latest_report", return_value=mock):
            r = client.get("/reports/latest")
        assert r.status_code == 200

    def test_latest_report_not_found(self, client):
        with patch("app.api.routes.reports.repo.get_latest_report", return_value=None):
            r = client.get("/reports/latest")
        assert r.status_code == 404

    def test_report_by_date_found(self, client):
        mock = {**self.MOCK_REPORTS[0], "points": []}
        with patch("app.api.routes.reports.repo.get_report_by_date", return_value=mock):
            r = client.get("/reports/2026-02-24")
        assert r.status_code == 200

    def test_report_by_date_not_found(self, client):
        with patch("app.api.routes.reports.repo.get_report_by_date", return_value=None):
            r = client.get("/reports/2026-01-01")
        assert r.status_code == 404

    def test_report_invalid_date_format(self, client):
        r = client.get("/reports/24-02-2026")
        assert r.status_code == 422


# ── /beaches ──────────────────────────────────────────────────────────────────

class TestBeaches:
    MOCK_POINTS = [
        {"number": 19, "beach_name": "Praia do Pontal da Barra",
         "address": "Frente ao Motonaútica", "lat": -9.697, "lon": -35.776,
         "latest_category": "suitable", "latest_date": date(2026, 2, 24),
         "latest_temperature": 27.0},
    ]

    MOCK_HISTORY = [
        {"collected_at": date(2026, 2, 24), "reab": "08/2026",
         "category": "suitable", "temperature": 27.0,
         "rainy": False, "collected_time": "06:38",
         "beach_name": "Praia do Pontal da Barra"},
    ]

    def test_list_beaches(self, client):
        with patch("app.api.routes.beaches.repo.list_beach_points", return_value=self.MOCK_POINTS):
            r = client.get("/beaches/")
        assert r.status_code == 200
        assert r.json()["total"] == 1

    def test_beach_history_found(self, client):
        with patch("app.api.routes.beaches.repo.get_point_history", return_value=self.MOCK_HISTORY):
            r = client.get("/beaches/19/history")
        assert r.status_code == 200
        assert r.json()["point"] == 19
        assert r.json()["total"] == 1

    def test_beach_history_not_found(self, client):
        with patch("app.api.routes.beaches.repo.get_point_history", return_value=[]):
            r = client.get("/beaches/99/history")
        assert r.status_code == 404

    def test_beach_trend_improved(self, client):
        history = [
            {**self.MOCK_HISTORY[0], "category": "suitable",   "collected_at": date(2026, 2, 24)},
            {**self.MOCK_HISTORY[0], "category": "unsuitable", "collected_at": date(2026, 2, 17)},
        ]
        with patch("app.api.routes.beaches.repo.get_point_history", return_value=history):
            r = client.get("/beaches/19/trend")
        assert r.status_code == 200
        assert r.json()["trend"] == "improved"

    def test_beach_trend_worsened(self, client):
        history = [
            {**self.MOCK_HISTORY[0], "category": "unsuitable", "collected_at": date(2026, 2, 24)},
            {**self.MOCK_HISTORY[0], "category": "suitable",   "collected_at": date(2026, 2, 17)},
        ]
        with patch("app.api.routes.beaches.repo.get_point_history", return_value=history):
            r = client.get("/beaches/19/trend")
        assert r.status_code == 200
        assert r.json()["trend"] == "worsened"


# ── /ranking + /compare ───────────────────────────────────────────────────────

class TestAnalysis:
    MOCK_RANKING = [
        {"number": 21, "beach_name": "Praia do Pontal da Barra",
         "address": "Frente ao SINDIFISCO", "total_weeks": 8,
         "unsuitable_weeks": 8, "pct_unsuitable": 100.0, "avg_temperature": 27.1},
    ]

    MOCK_COMPARE = [
        {"number": 25, "beach_name": "Praia da Pajuçara",
         "category_before": "suitable", "category_after": "unsuitable", "change": "worsened"},
        {"number": 30, "beach_name": "Praia de Cruz das Almas",
         "category_before": "unsuitable", "category_after": "suitable", "change": "improved"},
    ]

    def test_ranking(self, client):
        with patch("app.api.routes.analysis.repo.get_unsuitability_ranking", return_value=self.MOCK_RANKING):
            r = client.get("/ranking")
        assert r.status_code == 200
        assert r.json()["total"] == 1

    def test_compare(self, client):
        with patch("app.api.routes.analysis.repo.compare_reports", return_value=self.MOCK_COMPARE):
            r = client.get("/compare?before=2026-02-10&after=2026-02-24")
        assert r.status_code == 200
        body = r.json()
        assert body["summary"]["improved"] == 1
        assert body["summary"]["worsened"] == 1

    def test_compare_same_date_rejected(self, client):
        r = client.get("/compare?before=2026-02-24&after=2026-02-24")
        assert r.status_code == 400

    def test_update_status(self, client):
        r = client.get("/update/status")
        assert r.status_code == 200
        assert "running" in r.json()
