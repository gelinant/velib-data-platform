{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    on_schema_change='fail',
    unique_key=['bike_name', 'station_id', 'ingested_at'],
    order_by='(bike_name, station_id, ingested_at)'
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

-- first unnest: one row per station
stations_unnested as (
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

-- second unnest: one row per bike within each station
bikes_unnested as (
    select
        su.ingested_at,
        bike_json
    from (
        select
            ingested_at,
            arrayJoin(JSONExtractArrayRaw(station_json, 'bikes')) as bike_json
        from stations_unnested
    ) as su
),

parsed as (
    select
        source_bikes.ingested_at,
        JSONExtractString(bike_json, 'bikeName') as bike_name,
        accurateCastOrNull(JSONExtractString(bike_json, 'stationId'), 'Int64')
            as station_id,
        JSONExtractString(bike_json, 'bikeElectric') = 'yes' as bike_electric,
        JSONExtractString(bike_json, 'bikeStatus') as bike_status,
        accurateCastOrNull(JSONExtractString(bike_json, 'dockPosition'), 'Int64')
            as dock_position,
        accurateCastOrNull(JSONExtractString(bike_json, 'bikeRate'), 'Float64')
            as bike_rate,
        accurateCastOrNull(JSONExtractString(bike_json, 'numberOfRates'), 'Int64')
            as number_of_rates,
        -- lastRateDate is ISO-8601 string ("2026-04-14T13:53:57Z") or null
        case
            when JSONExtractString(bike_json, 'lastRateDate') = '' then null
            else parseDateTimeBestEffort(
                JSONExtractString(bike_json, 'lastRateDate')
            )
        end as last_rate_date,
        nullIf(JSONExtractString(bike_json, 'bikeBatteryLevel'), '')
            as bike_battery_level,
        nullIf(JSONExtractString(bike_json, 'bikeBlockCause'), '')
            as bike_block_cause
    from bikes_unnested as source_bikes
    where JSONExtractString(bike_json, 'bikeName') is not null
),

-- dedup within the same incremental batch to handle pipeline retries
deduped as (
    select
        bike_name,
        station_id,
        ingested_at,
        bike_electric,
        bike_status,
        dock_position,
        bike_rate,
        number_of_rates,
        last_rate_date,
        bike_battery_level,
        bike_block_cause
    from (
        select
            bike_name,
            station_id,
            ingested_at,
            bike_electric,
            bike_status,
            dock_position,
            bike_rate,
            number_of_rates,
            last_rate_date,
            bike_battery_level,
            bike_block_cause,
            row_number() over (
                partition by bike_name, station_id, ingested_at
                order by ingested_at desc
            ) as _rn
        from parsed
    )
    where _rn = 1
)

select
    bike_name,
    station_id,
    ingested_at,
    bike_electric,
    bike_status,
    dock_position,
    bike_rate,
    number_of_rates,
    last_rate_date,
    bike_battery_level,
    bike_block_cause
from deduped