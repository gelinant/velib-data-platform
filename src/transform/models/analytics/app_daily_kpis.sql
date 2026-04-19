{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    on_schema_change='fail',
    partition_by={'field': 'metric_date', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7)
) }}

with trips as (
    select
        bike_name,
        duration_s,
        distance_m,
        is_same_station,
        is_dock_shuffle,
        is_electric,
        timestamp(date(departure_ts)) as metric_date
    from {{ ref('fct_trips') }}

    {% if is_incremental() %}
        where departure_ts >= timestamp_sub(
            timestamp_trunc(current_timestamp, day), interval 7 day
        )
    {% endif %}
),

trip_agg as (
    select
        metric_date,
        count(*) as total_movements,
        countif(not is_same_station) as real_trips,
        countif(is_dock_shuffle) as dock_shuffles,
        count(distinct bike_name) as active_bikes,
        avg(if(not is_same_station, duration_s, null))
            as avg_duration_s,
        approx_quantiles(
            if(not is_same_station, duration_s, null), 100 ignore nulls
        )[offset(50)] as median_duration_s,
        sum(distance_m) as total_distance_m,
        avg(if(not is_same_station, distance_m, null))
            as avg_distance_m,
        safe_divide(
            countif(is_dock_shuffle), count(*)
        ) as dock_shuffle_ratio,
        countif(is_electric and not is_same_station)
            as electric_trip_count,
        safe_divide(
            countif(is_electric and not is_same_station),
            countif(not is_same_station)
        ) as electric_trip_ratio
    from trips
    group by metric_date
),

workshops as (
    select
        timestamp(date(disappeared_at)) as metric_date,
        count(*) as workshop_visits_count,
        avg(gap_hours) as avg_workshop_gap_hours,
        approx_quantiles(gap_hours, 100)[offset(50)]
            as median_workshop_gap_hours
    from {{ ref('fct_workshop_visits') }}

    {% if is_incremental() %}
        where disappeared_at >= timestamp_sub(
            timestamp_trunc(current_timestamp, day), interval 7 day
        )
    {% endif %}

    group by metric_date
)

select
    t.metric_date,
    t.total_movements,
    t.real_trips,
    t.dock_shuffles,
    t.dock_shuffle_ratio,
    t.active_bikes,
    t.avg_duration_s,
    t.median_duration_s,
    t.total_distance_m,
    t.avg_distance_m,
    t.electric_trip_count,
    t.electric_trip_ratio,
    w.avg_workshop_gap_hours,
    w.median_workshop_gap_hours,
    coalesce(w.workshop_visits_count, 0) as workshop_visits_count
from trip_agg as t
left join workshops as w
    on t.metric_date = w.metric_date
