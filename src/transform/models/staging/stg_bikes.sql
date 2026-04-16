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

-- first unnest: one row per station
stations_unnested as (
    select
        source.ingested_at,
        station_json
    from source
    cross join unnest(
        json_query_array(source.payload)
    ) as station_json
),

-- second unnest: one row per bike within each station
bikes_unnested as (
    select
        su.ingested_at,
        bike_json
    from stations_unnested as su
    cross join unnest(
        json_query_array(su.station_json, '$.bikes')
    ) as bike_json
),

parsed as (
    select
        source_bikes.ingested_at,
        json_value(bike_json, '$.bikeName') as bike_name,
        safe_cast(json_value(bike_json, '$.stationId') as int64) as station_id,
        json_value(bike_json, '$.bikeElectric') = 'yes' as bike_electric,
        json_value(bike_json, '$.bikeStatus') as bike_status,
        safe_cast(json_value(bike_json, '$.dockPosition') as int64)
            as dock_position,
        safe_cast(json_value(bike_json, '$.bikeRate') as float64) as bike_rate,
        safe_cast(json_value(bike_json, '$.numberOfRates') as int64)
            as number_of_rates,
        -- lastRateDate is ISO-8601 string ("2026-04-14T13:53:57Z") or null
        case
            when json_value(bike_json, '$.lastRateDate') is null then null
            else safe.parse_timestamp(
                '%FT%TZ', json_value(bike_json, '$.lastRateDate')
            )
        end as last_rate_date,
        nullif(json_value(bike_json, '$.bikeBatteryLevel'), '')
            as bike_battery_level,
        nullif(json_value(bike_json, '$.bikeBlockCause'), '')
            as bike_block_cause
    from bikes_unnested as source_bikes
    where json_value(bike_json, '$.bikeName') is not null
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
    from parsed
    qualify row_number() over (
        partition by bike_name, station_id, ingested_at
        order by ingested_at desc
    ) = 1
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
