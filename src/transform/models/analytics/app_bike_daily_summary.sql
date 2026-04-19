{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    on_schema_change='fail',
    partition_by={'field': 'trip_date', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7),
    cluster_by=['bike_name']
) }}

select
    bike_name,
    is_electric,
    timestamp(date(departure_ts)) as trip_date,
    count(*) as trip_count,
    sum(distance_m) as total_distance_m,
    sum(duration_s) as total_duration_s,
    avg(duration_s) as avg_duration_s,
    countif(is_dock_shuffle) as dock_shuffle_count,
    countif(is_same_station) as same_station_count
from {{ ref('fct_trips') }}

{% if is_incremental() %}
    where departure_ts >= timestamp_sub(
        timestamp_trunc(current_timestamp, day), interval 7 day
    )
{% endif %}

group by bike_name, trip_date, is_electric
