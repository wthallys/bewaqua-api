"""
Shared fixtures for all test modules.
"""

import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    """
    FastAPI TestClient with the DB initialization mocked out.
    The mock is applied before the app starts so the startup event
    never tries to open a real PostgreSQL connection.
    """
    with patch("app.db.connection.initialize_schema", return_value=None), \
         patch("app.db.connection.get_connection", return_value=MagicMock()):
        from fastapi.testclient import TestClient
        from app.api.main import app
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c


@pytest.fixture
def sample_report() -> dict:
    """A realistic parsed report dict (matches parse_report output)."""
    from datetime import date
    return {
        "collected_at": date(2026, 2, 24),
        "reab": "08/2026",
        "responsible": "CÍCERO JOSÉ DOS SANTOS",
        "source_file": "REAB-08-2026.pdf",
        "page_read": 3,
        "total_points": 3,
        "summary": {
            "suitable":     2,
            "unsuitable":   1,
            "rainy_points": 1,
            "avg_temp":     27.3,
            "max_temp":     29.9,
            "min_temp":     26.8,
        },
        "points": [
            {
                "number": 19, "beach_name": "Praia do Pontal da Barra",
                "address": "Frente ao Motonaútica",
                "location": "Praia do Pontal da Barra/Av. Assis Chateaubriand/Frente ao Motonaútica - 09°41'51,34\"S; 035°46'36,77\"W",
                "rainy": False, "temperature": 27.0, "time": "06:38",
                "category": "suitable", "lat": -9.6975944, "lon": -35.7768806,
            },
            {
                "number": 21, "beach_name": "Praia do Pontal da Barra",
                "address": "Frente ao SINDIFISCO",
                "location": "Praia do Pontal da Barra/Av. Assis Chateaubriand, frente ao SINDIFISCO - 09°40'38,38\"S; 035°45'14,82\"W",
                "rainy": True, "temperature": 27.2, "time": "06:52",
                "category": "unsuitable", "lat": -9.6773278, "lon": -35.7541167,
            },
            {
                "number": 30, "beach_name": "Praia de Cruz das Almas",
                "address": "RITZ Residence",
                "location": "Praia de Cruz das Almas/Av. Brigadeiro Eduardo Gomes, frente ao RITZ Residence - 09°38'18,60\"S; 035°41'53,53\"W",
                "rainy": False, "temperature": 27.0, "time": "08:03",
                "category": "suitable", "lat": -9.638500, "lon": -35.698203,
            },
        ],
        "parse_errors": [],
    }
