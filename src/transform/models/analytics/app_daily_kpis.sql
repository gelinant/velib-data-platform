with trips as (
    select
        bike_name,
        duration_s,
        distance_m,
        is_same_station,
        is_dock_shuffle,
        is_electric,
        toDateTime(toDate(departure_ts)) as metric_date
    from {{ ref('fct_trips') }}
),

trip_agg as (
    select
        metric_date,
        count(*) as total_movements,
        countIf(NOT is_same_station) as real_trips,
        countIf(is_dock_shuffle) as dock_shuffles,
        count(distinct bike_name) as active_bikes,
        avg(if(NOT is_same_station, duration_s, null))
            as avg_duration_s,
        quantile(0.5)(
            if(NOT is_same_station, duration_s, null)
        ) as median_duration_s,
        sum(distance_m) as total_distance_m,
        avg(if(NOT is_same_station, distance_m, null))
            as avg_distance_m,
        if(
            count(*) = 0, 0.0, countIf(is_dock_shuffle) / count(*)
        ) as dock_shuffle_ratio,
        countIf(is_electric AND NOT is_same_station)
            as electric_trip_count,
        if(
            countIf(NOT is_same_station) = 0,
            0.0,
            countIf(is_electric AND NOT is_same_station)
                / countIf(NOT is_same_station)
        ) as electric_trip_ratio
    from trips
    group by metric_date
),

workshops as (
    select
        toDateTime(toDate(disappeared_at)) as metric_date,
        count(*) as workshop_visits_count,
        avg(gap_hours) as avg_workshop_gap_hours,
        quantile(0.5)(gap_hours)
            as median_workshop_gap_hours
    from {{ ref('fct_workshop_visits') }}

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