-- Sanity check: stg_stations should have between 1000 and 2000 rows.
-- Vélib Paris network has ~1511 stations. Values outside this range indicate
-- a pipeline issue (truncated ingestion or unexpected duplication).
-- This test returns rows only when the count is out of range
-- (dbt test pattern).

with counts as (
    select count(*) as total_stations
    from {{ ref('stg_stations') }}
)

select total_stations
from counts
where
    total_stations < 1000
    or total_stations > 2000
