with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_details') }}

    {% if is_incremental() %}
        where ingested_at > (
            select
                coalesce(
                    max(this_table.ingested_at), timestamp('1970-01-01')
                )
            from {{ this }} as this_table
        )
    {% endif %}
),

-- payload is a JSON array at the root
unnested as (
    select
        source.ingested_at,
        station_json
    from source
    cross join unnest(
        json_query_array(source.payload)
    ) as station_json
),

parsed as (
    select
        source_unnested.ingested_at,
        json_value(station_json, '$.station.code') as station_code,
        json_value(station_json, '$.station.name') as station_name,
        json_value(station_json, '$.station.state') as station_state,
        json_value(station_json, '$.station.stationType') as station_type,
        safe_cast(
            json_value(station_json, '$.station.gps.latitude') as float64
        ) as latitude,
        safe_cast(
            json_value(station_json, '$.station.gps.longitude') as float64
        ) as longitude,
        safe_cast(json_value(station_json, '$.nbBike') as int64) as nb_bike,
        safe_cast(json_value(station_json, '$.nbEbike') as int64) as nb_ebike,
        safe_cast(json_value(station_json, '$.nbFreeDock') as int64)
            as nb_free_dock,
        safe_cast(json_value(station_json, '$.nbFreeEDock') as int64)
            as nb_free_edock,
        safe_cast(json_value(station_json, '$.nbDock') as int64) as nb_dock,
        safe_cast(json_value(station_json, '$.nbEDock') as int64) as nb_edock,
        -- total_capacity derived: all docks + all bikes currently docked
        (
            coalesce(
                safe_cast(json_value(station_json, '$.nbDock') as int64), 0
            )
            + coalesce(
                safe_cast(json_value(station_json, '$.nbEDock') as int64), 0
            )
            + coalesce(
                safe_cast(json_value(station_json, '$.nbBike') as int64), 0
            )
            + coalesce(
                safe_cast(json_value(station_json, '$.nbEbike') as int64), 0
            )
        ) as total_capacity,
        safe_cast(json_value(station_json, '$.densityLevel') as int64)
            as density_level,
        json_value(station_json, '$.kioskState') = 'yes' as kiosk_state,
        json_value(station_json, '$.creditCard') = 'yes' as credit_card,
        json_value(station_json, '$.overflow') = 'yes' as overflow,
        json_value(station_json, '$.overflowActivation')
        = 'yes' as overflow_activation,
        safe_cast(json_value(station_json, '$.maxBikeOverflow') as int64)
            as max_bike_overflow,
        safe_cast(json_value(station_json, '$.nbBikeOverflow') as int64)
            as nb_bike_overflow,
        safe_cast(json_value(station_json, '$.nbEBikeOverflow') as int64)
            as nb_ebike_overflow,
        safe_cast(
            json_value(station_json, '$.nbBikeBlockedToCollect') as int64
        ) as nb_bike_blocked_to_collect,
        safe_cast(
            json_value(station_json, '$.nbBikeBlockedToFixInStation') as int64
        ) as nb_bike_blocked_to_fix,
        safe_cast(json_value(station_json, '$.isAltitude') as int64)
        = 1 as is_altitude
    from unnested as source_unnested
    where json_value(station_json, '$.station.code') is not null
),

-- dedup within the same incremental batch to handle pipeline retries
deduped as (
    select
        station_code,
        ingested_at,
        station_name,
        station_state,
        station_type,
        latitude,
        longitude,
        nb_bike,
        nb_ebike,
        nb_free_dock,
        nb_free_edock,
        nb_dock,
        nb_edock,
        total_capacity,
        density_level,
        kiosk_state,
        credit_card,
        overflow,
        overflow_activation,
        max_bike_overflow,
        nb_bike_overflow,
        nb_ebike_overflow,
        nb_bike_blocked_to_collect,
        nb_bike_blocked_to_fix,
        is_altitude
    from parsed
    qualify row_number() over (
        partition by station_code, ingested_at
        order by ingested_at desc
    ) = 1
)

select
    station_code,
    ingested_at,
    station_name,
    station_state,
    station_type,
    latitude,
    longitude,
    nb_bike,
    nb_ebike,
    nb_free_dock,
    nb_free_edock,
    nb_dock,
    nb_edock,
    total_capacity,
    density_level,
    kiosk_state,
    credit_card,
    overflow,
    overflow_activation,
    max_bike_overflow,
    nb_bike_overflow,
    nb_ebike_overflow,
    nb_bike_blocked_to_collect,
    nb_bike_blocked_to_fix,
    is_altitude
from deduped
