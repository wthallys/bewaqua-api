"""
Unit tests for app/parser/extractors.py

These tests cover pure functions — no I/O, no database, no PDF.
"""

import pytest
from datetime import date

from app.parser.extractors import (
    get_cell,
    is_point_number,
    parse_temperature,
    parse_time,
    parse_rainy,
    parse_category,
    clean_date,
    extract_beach_name,
    extract_address,
    extract_coordinates,
    extract_metadata,
)


# ── get_cell ──────────────────────────────────────────────────────────────────

class TestGetCell:
    def test_returns_string(self):
        assert get_cell(["a", "b", "c"], 1) == "b"

    def test_none_cell_returns_empty(self):
        assert get_cell([None, None], 0) == ""

    def test_out_of_bounds_returns_empty(self):
        assert get_cell(["a"], 5) == ""

    def test_collapses_whitespace(self):
        assert get_cell(["  hello   world  "], 0) == "hello world"

    def test_multiline_collapses(self):
        assert get_cell(["line1\nline2"], 0) == "line1 line2"


# ── is_point_number ───────────────────────────────────────────────────────────

class TestIsPointNumber:
    @pytest.mark.parametrize("val", ["19", "20", "38", "100"])
    def test_valid_numbers(self, val):
        assert is_point_number(val) is True

    @pytest.mark.parametrize("val", ["0", "1000", "abc", "", " ", "19a"])
    def test_invalid(self, val):
        assert is_point_number(val) is False


# ── parse_temperature ─────────────────────────────────────────────────────────

class TestParseTemperature:
    def test_comma_decimal(self):
        assert parse_temperature("29,7") == 29.7

    def test_dot_decimal(self):
        assert parse_temperature("27.0") == 27.0

    def test_out_of_range_returns_none(self):
        assert parse_temperature("99,9") is None
        assert parse_temperature("5,0")  is None

    def test_invalid_string_returns_none(self):
        assert parse_temperature("N/A") is None
        assert parse_temperature("")    is None


# ── parse_time ────────────────────────────────────────────────────────────────

class TestParseTime:
    def test_strips_h_suffix(self):
        assert parse_time("06:38h") == "06:38"

    def test_no_suffix(self):
        assert parse_time("07:25") == "07:25"

    def test_strips_whitespace(self):
        assert parse_time("  08:00h  ") == "08:00"


# ── parse_rainy ───────────────────────────────────────────────────────────────

class TestParseRainy:
    def test_sim(self):
        assert parse_rainy("Sim") is True

    def test_nao(self):
        assert parse_rainy("Não") is False

    def test_case_insensitive(self):
        assert parse_rainy("SIM") is True
        assert parse_rainy("não") is False


# ── parse_category ────────────────────────────────────────────────────────────

class TestParseCategory:
    def test_propria(self):
        assert parse_category("Própria") == "suitable"

    def test_impropria(self):
        assert parse_category("Imprópria") == "unsuitable"

    def test_case_insensitive(self):
        assert parse_category("PRÓPRIA")   == "suitable"
        assert parse_category("imprópria") == "unsuitable"

    def test_unknown(self):
        assert parse_category("") == "unknown"


# ── clean_date ────────────────────────────────────────────────────────────────

class TestCleanDate:
    def test_double_slash(self):
        assert clean_date("24/02//2026") == "24/02/2026"

    def test_normal_date(self):
        assert clean_date("24/02/2026") == "24/02/2026"


# ── extract_beach_name ────────────────────────────────────────────────────────

class TestExtractBeachName:
    def test_extracts_before_slash(self):
        assert extract_beach_name(
            "Praia da Pajuçara/Av. Dr Antônio Gouveia..."
        ) == "Praia da Pajuçara"

    def test_rio(self):
        assert extract_beach_name(
            "Rio Pratagy/Ponte AL-101, Norte..."
        ) == "Rio Pratagy"

    def test_empty(self):
        assert extract_beach_name("") == ""


# ── extract_address ───────────────────────────────────────────────────────────

class TestExtractAddress:
    def test_removes_beach_name(self):
        addr = extract_address("Praia da Pajuçara/Av. Dr Antônio Gouveia, interseção com a Rua João Carneiro")
        assert "Praia da Pajuçara" not in addr
        assert "Av. Dr Antônio Gouveia" in addr

    def test_empty(self):
        assert extract_address("") == ""


# ── extract_coordinates ───────────────────────────────────────────────────────

class TestExtractCoordinates:
    LOCATION = (
        'Praia do Pontal da Barra/Av. Assis Chateaubriand/Frente ao Motonaútica '
        '- 09°41\'51,34"S; 035°46\'36,77"W'
    )

    def test_extracts_lat_lon(self):
        coords = extract_coordinates(self.LOCATION)
        assert coords is not None
        assert coords["lat"] < 0        # Southern hemisphere
        assert coords["lon"] < 0        # Western hemisphere
        assert abs(coords["lat"] - (-9.6975944)) < 0.001
        assert abs(coords["lon"] - (-35.7768806)) < 0.001

    def test_no_coords_returns_none(self):
        assert extract_coordinates("Praia da Pajuçara/Rua sem coordenadas") is None

    def test_both_components_present(self):
        coords = extract_coordinates(self.LOCATION)
        assert "lat" in coords
        assert "lon" in coords


# ── extract_metadata ─────────────────────────────────────────────────────────

class TestExtractMetadata:
    PAGE_TEXT = (
        "GERÊNCIA DE LABORATÓRIO – GELAB\n"
        "RESULTADO DE ENSAIOS ANALÍTICOS/BALNEABILIDADE DAS PRAIAS DE ALAGOAS\n"
        "REAB Nº/ANO: 08/2026\n"
        "DATA DE COLETA: 24/02//2026\n"
        "RESPONSÁVEL PELA COLETA: CÍCERO JOSÉ DOS SANTOS\n"
    )

    def test_extracts_date(self):
        meta = extract_metadata(self.PAGE_TEXT)
        assert meta["collected_at"] == date(2026, 2, 24)

    def test_extracts_reab(self):
        meta = extract_metadata(self.PAGE_TEXT)
        assert meta["reab"] == "08/2026"

    def test_extracts_responsible(self):
        meta = extract_metadata(self.PAGE_TEXT)
        assert "CÍCERO JOSÉ" in meta["responsible"]

    def test_missing_fields_absent_from_dict(self):
        meta = extract_metadata("no useful content here")
        assert "collected_at" not in meta
        assert "reab"         not in meta
