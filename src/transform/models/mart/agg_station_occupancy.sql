{{ config(tags=['daily']) }}

select
    station_id,
    toHour(ingested_at) as hour_of_day,
    toDayOfWeek(ingested_at) as day_of_week,
    count(*) as sample_count,
    avg(fill_ratio) as avg_fill_ratio,
    if(count(*) = 0, 0.0, countIf(is_empty) / count(*)) as pct_empty,
    if(count(*) = 0, 0.0, countIf(is_full) / count(*)) as pct_full
from {{ ref('int_station_status_unified') }}
where
    ingested_at >= now() - toIntervalDay(90)
    and is_installed
    and is_renting
group by station_id, hour_of_day, day_of_week