{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    on_schema_change='fail',
    unique_key=['station_code', 'ingested_at'],
    order_by='(station_code, ingested_at)'
) }}

with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_details') }}

    {% if is_incremental() %}
        where ingested_at > (
            select
                coalesce(
                    max(this_table.ingested_at), toDateTime('1970-01-01')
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
    from (
        select
            ingested_at,
            arrayJoin(JSONExtractArrayRaw(payload)) as station_json
        from source
    ) as source
),

parsed as (
    select
        source_unnested.ingested_at,
        JSONExtractString(station_json, 'station', 'code') as station_code,
        JSONExtractString(station_json, 'station', 'name') as station_name,
        JSONExtractString(station_json, 'station', 'state') as station_state,
        JSONExtractString(station_json, 'station', 'stationType') as station_type,
        accurateCastOrNull(
            JSONExtractString(station_json, 'station', 'gps', 'latitude'), 'Float64'
        ) as latitude,
        accurateCastOrNull(
            JSONExtractString(station_json, 'station', 'gps', 'longitude'), 'Float64'
        ) as longitude,
        accurateCastOrNull(JSONExtractString(station_json, 'nbBike'), 'Int64')
            as nb_bike,
        accurateCastOrNull(JSONExtractString(station_json, 'nbEbike'), 'Int64')
            as nb_ebike,
        accurateCastOrNull(JSONExtractString(station_json, 'nbFreeDock'), 'Int64')
            as nb_free_dock,
        accurateCastOrNull(JSONExtractString(station_json, 'nbFreeEDock'), 'Int64')
            as nb_free_edock,
        accurateCastOrNull(JSONExtractString(station_json, 'nbDock'), 'Int64')
            as nb_dock,
        accurateCastOrNull(JSONExtractString(station_json, 'nbEDock'), 'Int64')
            as nb_edock,
        -- total_capacity derived: all docks + all bikes currently docked
        (
            coalesce(
                accurateCastOrNull(JSONExtractString(station_json, 'nbDock'), 'Int64'), 0
            )
            + coalesce(
                accurateCastOrNull(JSONExtractString(station_json, 'nbEDock'), 'Int64'), 0
            )
            + coalesce(
                accurateCastOrNull(JSONExtractString(station_json, 'nbBike'), 'Int64'), 0
            )
            + coalesce(
                accurateCastOrNull(JSONExtractString(station_json, 'nbEbike'), 'Int64'), 0
            )
        ) as total_capacity,
        accurateCastOrNull(JSONExtractString(station_json, 'densityLevel'), 'Int64')
            as density_level,
        JSONExtractString(station_json, 'kioskState') = 'yes' as kiosk_state,
        JSONExtractString(station_json, 'creditCard') = 'yes' as credit_card,
        JSONExtractString(station_json, 'overflow') = 'yes' as overflow,
        JSONExtractString(station_json, 'overflowActivation')
        = 'yes' as overflow_activation,
        accurateCastOrNull(JSONExtractString(station_json, 'maxBikeOverflow'), 'Int64')
            as max_bike_overflow,
        accurateCastOrNull(JSONExtractString(station_json, 'nbBikeOverflow'), 'Int64')
            as nb_bike_overflow,
        accurateCastOrNull(JSONExtractString(station_json, 'nbEBikeOverflow'), 'Int64')
            as nb_ebike_overflow,
        accurateCastOrNull(
            JSONExtractString(station_json, 'nbBikeBlockedToCollect'), 'Int64'
        ) as nb_bike_blocked_to_collect,
        accurateCastOrNull(
            JSONExtractString(station_json, 'nbBikeBlockedToFixInStation'), 'Int64'
        ) as nb_bike_blocked_to_fix,
        accurateCastOrNull(JSONExtractString(station_json, 'isAltitude'), 'Int64')
        = 1 as is_altitude
    from unnested as source_unnested
    where JSONExtractString(station_json, 'station', 'code') is not null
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
    from (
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
            is_altitude,
            row_number() over (
                partition by station_code, ingested_at
                order by ingested_at desc
            ) as _rn
        from parsed
    )
    where _rn = 1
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