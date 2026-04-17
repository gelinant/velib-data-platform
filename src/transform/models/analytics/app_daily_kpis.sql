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
        is_short,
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
        count(*) as total_trips,
        count(distinct bike_name) as active_bikes,
        avg(duration_s) as avg_duration_s,
        approx_quantiles(duration_s, 100)[offset(50)] as median_duration_s,
        sum(distance_m) as total_distance_m,
        avg(distance_m) as avg_distance_m,
        countif(is_short) as short_trip_count,
        safe_divide(countif(is_short), count(*)) as short_trip_ratio,
        countif(is_same_station) as same_station_count,
        safe_divide(countif(is_same_station), count(*)) as same_station_ratio,
        countif(is_electric) as electric_trip_count,
        safe_divide(countif(is_electric), count(*)) as electric_trip_ratio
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
    t.total_trips,
    t.active_bikes,
    t.avg_duration_s,
    t.median_duration_s,
    t.total_distance_m,
    t.avg_distance_m,
    t.short_trip_count,
    t.short_trip_ratio,
    t.same_station_count,
    t.same_station_ratio,
    t.electric_trip_count,
    t.electric_trip_ratio,
    w.avg_workshop_gap_hours,
    w.median_workshop_gap_hours,
    coalesce(w.workshop_visits_count, 0) as workshop_visits_count
from trip_agg as t
left join workshops as w
    on t.metric_date = w.metric_date
