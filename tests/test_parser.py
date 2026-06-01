"""
Integration tests for app/parser/pdf_parser.py

Uses the real PDF uploaded earlier. If the PDF is not available,
tests are skipped gracefully.
"""

import pytest
from pathlib import Path
from datetime import date

PDF_PATH = Path("/mnt/user-data/uploads/relatorio.pdf")

pytestmark = pytest.mark.skipif(
    not PDF_PATH.exists(),
    reason="Real IMA-AL PDF not available in this environment",
)


@pytest.fixture(scope="module")
def parsed():
    from app.parser.pdf_parser import parse_report
    return parse_report(str(PDF_PATH), page=1)   # test PDF has 1 page


class TestParseReport:
    def test_returns_dict(self, parsed):
        assert isinstance(parsed, dict)

    def test_collected_at_is_correct(self, parsed):
        assert parsed["collected_at"] == date(2026, 2, 24)

    def test_reab_number(self, parsed):
        assert parsed["reab"] == "08/2026"

    def test_responsible_present(self, parsed):
        assert parsed["responsible"] is not None
        assert len(parsed["responsible"]) > 3

    def test_total_points(self, parsed):
        assert parsed["total_points"] == 20

    def test_no_parse_errors(self, parsed):
        assert parsed["parse_errors"] == []

    def test_summary_counts_add_up(self, parsed):
        s = parsed["summary"]
        assert s["suitable"] + s["unsuitable"] == parsed["total_points"]

    def test_all_points_have_required_fields(self, parsed):
        required = {"number", "beach_name", "category", "temperature", "rainy", "time"}
        for point in parsed["points"]:
            missing = required - point.keys()
            assert not missing, f"Point {point.get('number')} missing: {missing}"

    def test_all_points_have_coordinates(self, parsed):
        for point in parsed["points"]:
            assert point["lat"] is not None, f"Point {point['number']} missing lat"
            assert point["lon"] is not None, f"Point {point['number']} missing lon"

    def test_coordinates_in_alagoas_bounds(self, parsed):
        # Alagoas: roughly lat -8.8 to -10.5, lon -35.1 to -38.2
        for point in parsed["points"]:
            assert -10.5 <= point["lat"] <= -8.8,  f"Point {point['number']} lat out of bounds"
            assert -38.2 <= point["lon"] <= -35.1, f"Point {point['number']} lon out of bounds"

    def test_categories_are_valid(self, parsed):
        valid = {"suitable", "unsuitable"}
        for point in parsed["points"]:
            assert point["category"] in valid, f"Point {point['number']} invalid category"

    def test_temperatures_in_range(self, parsed):
        for point in parsed["points"]:
            if point["temperature"] is not None:
                assert 10 <= point["temperature"] <= 50
