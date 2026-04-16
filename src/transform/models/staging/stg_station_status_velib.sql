with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_details') }}

    {% if is_incremental() %}
        where ingested_at > (
            select coalesce(max(ingested_at), timestamp('1970-01-01'))
            from {{ this }}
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
        lax_string(
            json_value(station_json, '$.station.code')
        ) as station_code,
        lax_string(
            json_value(station_json, '$.station.name')
        ) as station_name,
        lax_string(
            json_value(station_json, '$.station.state')
        ) as station_state,
        lax_string(
            json_value(station_json, '$.station.stationType')
        ) as station_type,
        lax_float64(
            json_value(station_json, '$.station.gps.latitude')
        ) as latitude,
        lax_float64(
            json_value(station_json, '$.station.gps.longitude')
        ) as longitude,
        lax_int64(json_value(station_json, '$.nbBike')) as nb_bike,
        lax_int64(json_value(station_json, '$.nbEbike')) as nb_ebike,
        lax_int64(json_value(station_json, '$.nbFreeDock')) as nb_free_dock,
        lax_int64(json_value(station_json, '$.nbFreeEDock')) as nb_free_edock,
        lax_int64(json_value(station_json, '$.nbDock')) as nb_dock,
        lax_int64(json_value(station_json, '$.nbEDock')) as nb_edock,
        -- total_capacity derived: all docks + all bikes currently docked
        (
            coalesce(lax_int64(json_value(station_json, '$.nbDock')), 0)
            + coalesce(lax_int64(json_value(station_json, '$.nbEDock')), 0)
            + coalesce(lax_int64(json_value(station_json, '$.nbBike')), 0)
            + coalesce(lax_int64(json_value(station_json, '$.nbEbike')), 0)
        ) as total_capacity,
        lax_int64(json_value(station_json, '$.densityLevel')) as density_level,
        json_value(station_json, '$.kioskState') = 'yes' as kiosk_state,
        json_value(station_json, '$.creditCard') = 'yes' as credit_card,
        json_value(station_json, '$.overflow') = 'yes' as overflow,
        json_value(station_json, '$.overflowActivation')
        = 'yes' as overflow_activation,
        lax_int64(
            json_value(station_json, '$.maxBikeOverflow')
        ) as max_bike_overflow,
        lax_int64(
            json_value(station_json, '$.nbBikeOverflow')
        ) as nb_bike_overflow,
        lax_int64(
            json_value(station_json, '$.nbEBikeOverflow')
        ) as nb_ebike_overflow,
        lax_int64(
            json_value(station_json, '$.nbBikeBlockedToCollect')
        ) as nb_bike_blocked_to_collect,
        lax_int64(
            json_value(station_json, '$.nbBikeBlockedToFixInStation')
        ) as nb_bike_blocked_to_fix,
        lax_int64(json_value(station_json, '$.isAltitude')) = 1 as is_altitude
    from unnested as source_unnested
    where lax_string(json_value(station_json, '$.station.code')) is not null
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
