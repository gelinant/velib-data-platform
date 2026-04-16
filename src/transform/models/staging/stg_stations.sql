with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_information') }}
),

unnested as (
    select
        source.ingested_at,
        station_json
    from source
    cross join unnest(
        json_query_array(source.payload, '$.data.stations')
    ) as station_json
),

parsed as (
    select
        ingested_at,
        lax_int64(json_value(station_json, '$.station_id')) as station_id,
        lax_string(json_value(station_json, '$.stationCode')) as station_code,
        lax_string(json_value(station_json, '$.name')) as station_name,
        lax_float64(json_value(station_json, '$.lat')) as latitude,
        lax_float64(json_value(station_json, '$.lon')) as longitude,
        lax_int64(json_value(station_json, '$.capacity')) as station_capacity,
        lax_string(
            json_value(station_json, '$.station_opening_hours')
        ) as opening_hours
    from unnested
    where lax_int64(json_value(station_json, '$.station_id')) is not null
),

deduped as (
    select
        station_id,
        station_code,
        station_name,
        latitude,
        longitude,
        station_capacity,
        opening_hours,
        min(ingested_at) over (
            partition by station_id
        ) as first_seen_at,
        max(ingested_at) over (
            partition by station_id
        ) as last_seen_at
    from parsed
    qualify row_number() over (
        partition by station_id
        order by ingested_at desc
    ) = 1
)

select
    station_id,
    station_code,
    station_name,
    latitude,
    longitude,
    station_capacity,
    opening_hours,
    first_seen_at,
    last_seen_at
from deduped
