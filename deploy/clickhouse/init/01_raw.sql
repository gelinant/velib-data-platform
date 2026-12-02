-- Velib data platform: ClickHouse raw landing schema.
-- Executed once by the ClickHouse docker image on first start
-- (mounted at /docker-entrypoint-initdb.d).
--
-- The raw landing database is `raw_velib` (env VELIB_CH_DB). Table names
-- match the dbt sources exactly: raw_velib.station_information,
-- raw_velib.station_status, raw_velib.station_details. `velib` is the
-- default dbt target database for tooling that has no explicit schema.

CREATE DATABASE IF NOT EXISTS velib;
CREATE DATABASE IF NOT EXISTS raw_velib;

-- Application user for the pipeline and dbt. The image's `default` user is
-- restricted to the loopback, so the stack connects as `velib` over the LAN.
-- Dev-only password (matches VELIB_CH_PASSWORD in .env, gitignored); change
-- before any public exposure.
CREATE USER IF NOT EXISTS velib IDENTIFIED WITH sha256_password BY 'velib-dev-pass'
SETTINGS PROFILE default;
GRANT SELECT, INSERT, ALTER, CREATE DATABASE, CREATE TABLE, CREATE VIEW,
      DROP TABLE, DROP VIEW, TRUNCATE ON *.* TO velib;

CREATE TABLE IF NOT EXISTS raw_velib.station_information
(
    table_name   String,
    ingested_at  DateTime64(3, 'UTC'),
    record_count UInt32,
    size_bytes   UInt32,
    payload      String
)
ENGINE = MergeTree
ORDER BY ingested_at;

CREATE TABLE IF NOT EXISTS raw_velib.station_status
(
    table_name   String,
    ingested_at  DateTime64(3, 'UTC'),
    record_count UInt32,
    size_bytes   UInt32,
    payload      String
)
ENGINE = MergeTree
ORDER BY ingested_at;

CREATE TABLE IF NOT EXISTS raw_velib.station_details
(
    table_name   String,
    ingested_at  DateTime64(3, 'UTC'),
    record_count UInt32,
    size_bytes   UInt32,
    payload      String
)
ENGINE = MergeTree
ORDER BY ingested_at;
