with source as (
    select
        ingested_at,
        payload
    from {{ source('raw_velib', 'station_status') }}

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
        safe_cast(json_value(station_json, '$.station_id') as int64)
            as station_id,
        timestamp_seconds(
            safe_cast(json_value(station_json, '$.last_reported') as int64)
        ) as last_reported,
        safe_cast(
            json_value(station_json, '$.num_bikes_available') as int64
        ) as num_bikes_available,
        -- mechanical: first element of num_bikes_available_types array
        safe_cast(
            json_value(
                json_query_array(
                    station_json, '$.num_bikes_available_types'
                )[offset(0)],
                '$.mechanical'
            ) as int64
        ) as num_mechanical,
        -- ebike: second element of num_bikes_available_types array
        safe_cast(
            json_value(
                json_query_array(
                    station_json, '$.num_bikes_available_types'
                )[offset(1)],
                '$.ebike'
            ) as int64
        ) as num_ebike,
        safe_cast(
            json_value(station_json, '$.num_docks_available') as int64
        ) as num_docks_available,
        safe_cast(json_value(station_json, '$.is_installed') as int64)
        = 1 as is_installed,
        safe_cast(json_value(station_json, '$.is_renting') as int64)
        = 1 as is_renting,
        safe_cast(json_value(station_json, '$.is_returning') as int64)
        = 1 as is_returning
    from unnested as source_unnested
    where json_value(station_json, '$.station_id') is not null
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
