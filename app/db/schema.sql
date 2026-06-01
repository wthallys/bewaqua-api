-- ─────────────────────────────────────────────────────────────────────────────
-- Bewaqua — Schema PostgreSQL
-- ─────────────────────────────────────────────────────────────────────────────

-- Weekly collection report
CREATE TABLE IF NOT EXISTS reports (
    id             SERIAL PRIMARY KEY,
    reab           TEXT        NOT NULL,              -- "08/2026"
    collected_at   DATE        NOT NULL UNIQUE,       -- 2026-02-24
    responsible    TEXT,
    source_file    TEXT,
    total_points   INTEGER,
    suitable       INTEGER,
    unsuitable     INTEGER,
    rainy_points   INTEGER,
    avg_temp       NUMERIC(4,1),
    max_temp       NUMERIC(4,1),
    min_temp       NUMERIC(4,1),
    imported_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Fixed collection points (don't change week to week)
CREATE TABLE IF NOT EXISTS beach_points (
    number         INTEGER PRIMARY KEY,               -- 19 to 38
    beach_name     TEXT        NOT NULL,
    address        TEXT,
    lat            NUMERIC(10,7),
    lon            NUMERIC(10,7),
    active         BOOLEAN     NOT NULL DEFAULT TRUE
);

-- One measurement per point per report
CREATE TABLE IF NOT EXISTS measurements (
    id             SERIAL PRIMARY KEY,
    report_id      INTEGER     NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    point_number   INTEGER     NOT NULL REFERENCES beach_points(number),
    collected_at   DATE        NOT NULL,              -- denormalized for query convenience
    rainy          BOOLEAN     NOT NULL,
    temperature    NUMERIC(4,1),
    collected_time TEXT,                              -- "07:25"
    category       TEXT        NOT NULL               -- "suitable" | "unsuitable"
        CHECK (category IN ('suitable', 'unsuitable')),
    UNIQUE (report_id, point_number)
);

-- Indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_measurements_point    ON measurements(point_number);
CREATE INDEX IF NOT EXISTS idx_measurements_date     ON measurements(collected_at);
CREATE INDEX IF NOT EXISTS idx_measurements_category ON measurements(category);
CREATE INDEX IF NOT EXISTS idx_reports_date          ON reports(collected_at DESC);
