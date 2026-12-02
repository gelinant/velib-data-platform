{{ config(tags=['daily']) }}

with clean_trips as (
    select
        is_electric,
        duration_s,
        distance_m,
        is_dock_shuffle,
        toHour(departure_ts) as hour_of_day,
        toDayOfWeek(departure_ts) as day_of_week
    from {{ ref('fct_trips') }}
    where
        departure_ts >= now() - toIntervalDay(365)
        and duration_s > 0
        and duration_s < {{ var('workshop_threshold_hours') }} * 3600
)

select
    hour_of_day,
    day_of_week,
    is_electric,
    count(*) as trip_count,
    avg(duration_s) as avg_duration_s,
    quantile(0.5)(duration_s) as median_duration_s,
    avg(distance_m) as avg_distance_m,
    if(count(*) = 0, 0.0, countIf(is_dock_shuffle) / count(*)) as dock_shuffle_ratio
from clean_trips
group by hour_of_day, day_of_week, is_electric