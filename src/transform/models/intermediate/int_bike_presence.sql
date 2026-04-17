{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    on_schema_change='append_new_columns',
    partition_by={'field': 'ingested_at', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7),
    cluster_by=['bike_name']
) }}

with base as (
    select
        bike_name,
        station_id,
        dock_position,
        ingested_at,
        bike_electric
    from {{ ref('stg_bikes') }}
    where
        station_id is not null

        {% if is_incremental() %}
            and ingested_at >= timestamp_sub(
                timestamp_trunc(current_timestamp, day), interval 7 day
            )
        {% endif %}

    -- a bike can only be at one station/dock at a time; collapse duplicates
    -- when upstream reports the same bike at two places in the same ingest
    qualify row_number() over (
        partition by bike_name, ingested_at
        order by station_id, dock_position
    ) = 1
)

select
    bike_name,
    station_id,
    dock_position,
    ingested_at,
    bike_electric,
    lag(station_id) over w as prev_station_id,
    lag(dock_position) over w as prev_dock_position,
    lag(ingested_at) over w as prev_ingested_at,
    lead(station_id) over w as next_station_id,
    lead(dock_position) over w as next_dock_position,
    lead(ingested_at) over w as next_ingested_at
from base
window w as (partition by bike_name order by ingested_at)
