with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_status') }}

    {% if is_incremental() %}
        where ingested_at > (
            select coalesce(max(ingested_at), timestamp('1970-01-01'))
            from {{ this }}
        )
    {% endif %}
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
        source_unnested.ingested_at,
        lax_int64(json_value(station_json, '$.station_id')) as station_id,
        timestamp_seconds(
            lax_int64(json_value(station_json, '$.last_reported'))
        ) as last_reported,
        lax_int64(
            json_value(station_json, '$.num_bikes_available')
        ) as num_bikes_available,
        -- mechanical: first element of num_bikes_available_types array
        lax_int64(
            json_value(
                json_query_array(
                    station_json, '$.num_bikes_available_types'
                )[offset(0)],
                '$.mechanical'
            )
        ) as num_mechanical,
        -- ebike: second element of num_bikes_available_types array
        lax_int64(
            json_value(
                json_query_array(
                    station_json, '$.num_bikes_available_types'
                )[offset(1)],
                '$.ebike'
            )
        ) as num_ebike,
        lax_int64(
            json_value(station_json, '$.num_docks_available')
        ) as num_docks_available,
        lax_int64(json_value(station_json, '$.is_installed'))
        = 1 as is_installed,
        lax_int64(json_value(station_json, '$.is_renting')) = 1 as is_renting,
        lax_int64(json_value(station_json, '$.is_returning'))
        = 1 as is_returning
    from unnested as source_unnested
    where lax_int64(json_value(station_json, '$.station_id')) is not null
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
    from parsed
    qualify row_number() over (
        partition by station_id, ingested_at
        order by ingested_at desc
    ) = 1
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
