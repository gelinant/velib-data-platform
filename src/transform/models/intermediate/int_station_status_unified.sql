with gbfs as (
    select
        station_id,
        ingested_at,
        num_bikes_available,
        num_mechanical,
        num_ebike,
        num_docks_available,
        is_installed,
        is_renting,
        is_returning
    from {{ ref('stg_station_status_gbfs') }}
),

stations as (
    select
        station_id,
        station_code,
        station_capacity
    from {{ ref('stg_stations') }}
),

velib as (
    select
        station_code,
        ingested_at,
        station_state,
        density_level,
        kiosk_state,
        overflow
    from {{ ref('stg_station_status_velib') }}
)

select
    gbfs.station_id as station_id,
    gbfs.ingested_at as ingested_at,
    stations.station_capacity as station_capacity,
    gbfs.num_bikes_available as num_bikes_available,
    gbfs.num_mechanical as num_mechanical,
    gbfs.num_ebike as num_ebike,
    gbfs.num_docks_available as num_docks_available,
    gbfs.is_installed as is_installed,
    gbfs.is_renting as is_renting,
    gbfs.is_returning as is_returning,
    velib.station_state as station_state,
    velib.density_level as density_level,
    velib.kiosk_state as kiosk_state,
    velib.overflow as overflow,
    if(stations.station_capacity = 0, 0.0, gbfs.num_bikes_available / stations.station_capacity)
        as fill_ratio,
    gbfs.num_bikes_available = 0 as is_empty,
    gbfs.num_docks_available = 0 as is_full
from gbfs
left join stations
    on gbfs.station_id = stations.station_id
left join velib
    on
        stations.station_code = velib.station_code
        and gbfs.ingested_at = velib.ingested_at