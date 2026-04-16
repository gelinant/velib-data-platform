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

    {% if is_incremental() %}
        where ingested_at >= (
            select timestamp_sub(max(this_table.ingested_at), interval 1 day)
            from {{ this }} as this_table
        )
    {% endif %}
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

    {% if is_incremental() %}
        where ingested_at >= (
            select timestamp_sub(max(this_table.ingested_at), interval 1 day)
            from {{ this }} as this_table
        )
    {% endif %}
)

select
    gbfs.station_id,
    gbfs.ingested_at,
    stations.station_capacity,
    gbfs.num_bikes_available,
    gbfs.num_mechanical,
    gbfs.num_ebike,
    gbfs.num_docks_available,
    gbfs.is_installed,
    gbfs.is_renting,
    gbfs.is_returning,
    velib.station_state,
    velib.density_level,
    velib.kiosk_state,
    velib.overflow,
    safe_divide(gbfs.num_bikes_available, stations.station_capacity)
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
