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
    geoDistance(
        toFloat64(departure.longitude), toFloat64(departure.latitude),
        toFloat64(arrival.longitude), toFloat64(arrival.latitude)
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