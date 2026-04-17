{{ config(materialized='view') }}

select
    bike.bike_name,
    bike.bike_electric,
    bike.bike_rate,
    bike.number_of_rates,
    bike.bike_battery_level,
    bike.bike_block_cause,
    bike.last_seen_at,
    bike.station_id,
    station.station_name,
    station.latitude,
    station.longitude
from {{ ref('int_bike_latest') }} as bike
inner join {{ ref('stg_stations') }} as station
    on bike.station_id = station.station_id
