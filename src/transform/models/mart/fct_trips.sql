with trips as (
    select
        transition_id as trip_id,
        bike_name,
        bike_electric as is_electric,
        departure_station_id,
        arrival_station_id,
        disappeared_at as departure_ts,
        reappeared_at as arrival_ts,
        gap_duration_s as duration_s
    from {{ ref('int_bike_transitions') }}
    where
        transition_type = 'trip'
        and departure_station_id != arrival_station_id

        {% if is_incremental() %}
            and disappeared_at >= (
                select
                    timestamp_sub(
                        max(this_table.departure_ts), interval 7 day
                    )
                from {{ this }} as this_table
            )
        {% endif %}
)

select
    trips.trip_id,
    trips.bike_name,
    trips.is_electric,
    trips.departure_station_id,
    trips.arrival_station_id,
    trips.departure_ts,
    trips.arrival_ts,
    trips.duration_s,
    st_distance(
        st_geogpoint(departure.longitude, departure.latitude),
        st_geogpoint(arrival.longitude, arrival.latitude)
    ) as distance_m,
    trips.duration_s < ({{ var('short_trip_max_minutes') }} * 60) as is_short
from trips
inner join {{ ref('stg_stations') }} as departure
    on trips.departure_station_id = departure.station_id
inner join {{ ref('stg_stations') }} as arrival
    on trips.arrival_station_id = arrival.station_id
