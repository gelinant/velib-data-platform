{{ config(tags=['daily']) }}

select
    station_id,
    count(*) as sample_count,
    avg(fill_ratio) as avg_fill_ratio,
    stddevSamp(fill_ratio) as stddev_fill_ratio,
    min(fill_ratio) as min_fill_ratio,
    max(fill_ratio) as max_fill_ratio,
    if(count(*) = 0, 0.0, countIf(is_empty) / count(*)) as pct_empty,
    if(count(*) = 0, 0.0, countIf(is_full) / count(*)) as pct_full,
    dense_rank() over (order by stddevSamp(fill_ratio) desc) as volatility_rank,
    dense_rank() over (order by stddevSamp(fill_ratio) asc) as stability_rank
from {{ ref('int_station_status_unified') }}
where
    ingested_at >= now() - toIntervalDay(90)
    and is_installed
    and is_renting
    and fill_ratio is not null
group by station_id