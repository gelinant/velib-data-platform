{{ config(tags=['daily']) }}

select
    station_id,
    count(*) as sample_count,
    avg(fill_ratio) as avg_fill_ratio,
    stddev(fill_ratio) as stddev_fill_ratio,
    min(fill_ratio) as min_fill_ratio,
    max(fill_ratio) as max_fill_ratio,
    safe_divide(countif(is_empty), count(*)) as pct_empty,
    safe_divide(countif(is_full), count(*)) as pct_full,
    dense_rank() over (order by stddev(fill_ratio) desc) as volatility_rank,
    dense_rank() over (order by stddev(fill_ratio) asc) as stability_rank
from {{ ref('int_station_status_unified') }}
where
    ingested_at >= timestamp_sub(current_timestamp(), interval 90 day)
    and is_installed
    and is_renting
    and fill_ratio is not null
group by station_id
