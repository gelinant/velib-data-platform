with base as (
    select
        bike_name,
        station_id,
        dock_position,
        ingested_at,
        bike_electric
    from (
        select
            bike_name,
            station_id,
            dock_position,
            ingested_at,
            bike_electric,
            row_number() over (
                partition by bike_name, ingested_at
                order by station_id, dock_position
            ) as _rn
        from {{ ref('stg_bikes') }}
        where
            station_id is not null
    )
    where _rn = 1
)

select
    bike_name,
    station_id,
    dock_position,
    ingested_at,
    bike_electric,
    lagInFrame(station_id) over w as prev_station_id,
    lagInFrame(dock_position) over w as prev_dock_position,
    lagInFrame(ingested_at) over w as prev_ingested_at,
    leadInFrame(station_id) over w as next_station_id,
    leadInFrame(dock_position) over w as next_dock_position,
    leadInFrame(ingested_at) over w as next_ingested_at
from base
window w as (partition by bike_name order by ingested_at)