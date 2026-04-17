select
    station_id,
    extract(hour from ingested_at) as hour_of_day,
    extract(dayofweek from ingested_at) as day_of_week,
    count(*) as sample_count,
    avg(fill_ratio) as avg_fill_ratio,
    safe_divide(countif(is_empty), count(*)) as pct_empty,
    safe_divide(countif(is_full), count(*)) as pct_full
from {{ ref('int_station_status_unified') }}
where
    is_installed
    and is_renting
group by station_id, hour_of_day, day_of_week
