{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    on_schema_change='fail',
    partition_by={'field': 'disappeared_at', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7),
    cluster_by=['bike_name']
) }}

select
    transition_id as visit_id,
    bike_name,
    disappeared_at,
    reappeared_at,
    departure_station_id as station_before_id,
    arrival_station_id as station_after_id,
    gap_duration_s / 3600.0 as gap_hours
from {{ ref('int_bike_transitions') }}
where
    transition_type = 'workshop'

    {% if is_incremental() %}
        and disappeared_at >= timestamp_sub(
            timestamp_trunc(current_timestamp, day), interval 7 day
        )
    {% endif %}
