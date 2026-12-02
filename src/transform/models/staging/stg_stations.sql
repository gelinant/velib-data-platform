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
    from (
        select
            ingested_at,
            arrayJoin(JSONExtractArrayRaw(payload, 'data', 'stations')) as station_json
        from source
    ) as source
),

parsed as (
    select
        ingested_at,
        accurateCastOrNull(JSONExtractString(station_json, 'station_id'), 'Int64')
            as station_id,
        JSONExtractString(station_json, 'stationCode') as station_code,
        JSONExtractString(station_json, 'name') as station_name,
        accurateCastOrNull(JSONExtractString(station_json, 'lat'), 'Float64')
            as latitude,
        accurateCastOrNull(JSONExtractString(station_json, 'lon'), 'Float64')
            as longitude,
        accurateCastOrNull(JSONExtractString(station_json, 'capacity'), 'Int64')
            as station_capacity,
        JSONExtractString(station_json, 'station_opening_hours') as opening_hours
    from unnested
    where JSONExtractString(station_json, 'station_id') is not null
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
        ) as last_seen_at,
        row_number() over (
            partition by station_id
            order by ingested_at desc
        ) as _rn
    from parsed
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
where _rn = 1