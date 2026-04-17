{{ config(materialized='view') }}

select
    bike.bike_name,
    bike.bike_electric,
    bike.bike_rate,
    bike.number_of_rates,
    bike.bike_battery_level,
    bike.bike_block_cause,
    bike.last_seen_at,
    station.station_id,
    station.station_name,
    station.latitude,
    station.longitude
from {{ ref('int_bike_latest') }} as bike
inner join {{ ref('stg_bikes') }} as last_obs
    on
        bike.bike_name = last_obs.bike_name
        and bike.last_seen_at = last_obs.ingested_at
inner join {{ ref('stg_stations') }} as station
    on last_obs.station_id = station.station_id
