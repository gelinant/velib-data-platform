{{ config(tags=['daily']) }}

with clean_trips as (
    select
        is_electric,
        duration_s,
        distance_m,
        is_dock_shuffle,
        extract(hour from departure_ts) as hour_of_day,
        extract(dayofweek from departure_ts) as day_of_week
    from {{ ref('fct_trips') }}
    where
        departure_ts >= timestamp_sub(current_timestamp(), interval 365 day)
        and duration_s > 0
        and duration_s < {{ var('workshop_threshold_hours') }} * 3600
)

select
    hour_of_day,
    day_of_week,
    is_electric,
    count(*) as trip_count,
    avg(duration_s) as avg_duration_s,
    approx_quantiles(duration_s, 100)[offset(50)] as median_duration_s,
    avg(distance_m) as avg_distance_m,
    safe_divide(countif(is_dock_shuffle), count(*)) as dock_shuffle_ratio
from clean_trips
group by hour_of_day, day_of_week, is_electric
