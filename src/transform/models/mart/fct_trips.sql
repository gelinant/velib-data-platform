{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    on_schema_change='append_new_columns',
    partition_by={'field': 'departure_ts', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7),
    cluster_by=['bike_name']
) }}

with trips as (
    select
        transition_id as trip_id,
        bike_name,
        bike_electric as is_electric,
        departure_station_id,
        arrival_station_id,
        departure_dock_position,
        arrival_dock_position,
        disappeared_at as departure_ts,
        reappeared_at as arrival_ts,
        gap_duration_s as duration_s
    from {{ ref('int_bike_transitions') }}
    where
        transition_type = 'trip'

        {% if is_incremental() %}
            and disappeared_at >= timestamp_sub(
                timestamp_trunc(current_timestamp, day), interval 7 day
            )
        {% endif %}
)

select
    trips.trip_id,
    trips.bike_name,
    trips.is_electric,
    trips.departure_station_id,
    trips.arrival_station_id,
    trips.departure_dock_position,
    trips.arrival_dock_position,
    trips.departure_ts,
    trips.arrival_ts,
    trips.duration_s,
    st_distance(
        st_geogpoint(departure.longitude, departure.latitude),
        st_geogpoint(arrival.longitude, arrival.latitude)
    ) as distance_m,
    trips.departure_station_id = trips.arrival_station_id as is_same_station,
    (trips.departure_station_id = trips.arrival_station_id)
    and (
        trips.departure_dock_position = trips.arrival_dock_position
        or trips.duration_s < {{ var('ingestion_cadence_minutes') }} * 60 * 2.5
    ) as is_dock_shuffle
from trips
inner join {{ ref('stg_stations') }} as departure
    on trips.departure_station_id = departure.station_id
inner join {{ ref('stg_stations') }} as arrival
    on trips.arrival_station_id = arrival.station_id
