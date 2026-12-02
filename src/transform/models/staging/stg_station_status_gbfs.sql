{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    on_schema_change='fail',
    unique_key=['station_id', 'ingested_at'],
    order_by='(station_id, ingested_at)'
) }}

with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_status') }}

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

unnested as (
    select
        source.ingested_at,
        station_json
    from (
        select
            ingested_at,
            arrayJoin(JSONExtractArrayRaw(payload, 'data', 'stations')) as station_json
        from source
    ) as source
),

parsed as (
    select
        source_unnested.ingested_at,
        accurateCastOrNull(JSONExtractString(station_json, 'station_id'), 'Int64')
            as station_id,
        toDateTime(
            accurateCastOrNull(JSONExtractString(station_json, 'last_reported'), 'Int64')
        ) as last_reported,
        accurateCastOrNull(
            JSONExtractString(station_json, 'num_bikes_available'), 'Int64'
        ) as num_bikes_available,
        -- mechanical: first element of num_bikes_available_types array
        accurateCastOrNull(
            JSONExtractString(
                JSONExtractArrayRaw(station_json, 'num_bikes_available_types')[1],
                'mechanical'
            ),
            'Int64'
        ) as num_mechanical,
        -- ebike: second element of num_bikes_available_types array
        accurateCastOrNull(
            JSONExtractString(
                JSONExtractArrayRaw(station_json, 'num_bikes_available_types')[2],
                'ebike'
            ),
            'Int64'
        ) as num_ebike,
        accurateCastOrNull(
            JSONExtractString(station_json, 'num_docks_available'), 'Int64'
        ) as num_docks_available,
        accurateCastOrNull(JSONExtractString(station_json, 'is_installed'), 'Int64')
        = 1 as is_installed,
        accurateCastOrNull(JSONExtractString(station_json, 'is_renting'), 'Int64')
        = 1 as is_renting,
        accurateCastOrNull(JSONExtractString(station_json, 'is_returning'), 'Int64')
        = 1 as is_returning
    from unnested as source_unnested
    where JSONExtractString(station_json, 'station_id') is not null
),

-- dedup within the same incremental batch to handle pipeline retries
deduped as (
    select
        station_id,
        ingested_at,
        last_reported,
        num_bikes_available,
        num_mechanical,
        num_ebike,
        num_docks_available,
        is_installed,
        is_renting,
        is_returning
    from (
        select
            station_id,
            ingested_at,
            last_reported,
            num_bikes_available,
            num_mechanical,
            num_ebike,
            num_docks_available,
            is_installed,
            is_renting,
            is_returning,
            row_number() over (
                partition by station_id, ingested_at
                order by ingested_at desc
            ) as _rn
        from parsed
    )
    where _rn = 1
)

select
    station_id,
    ingested_at,
    last_reported,
    num_bikes_available,
    num_mechanical,
    num_ebike,
    num_docks_available,
    is_installed,
    is_renting,
    is_returning
from deduped