with transitions as (
    select
        bike_name,
        bike_electric,
        station_id as departure_station_id,
        next_station_id as arrival_station_id,
        dock_position as departure_dock_position,
        next_dock_position as arrival_dock_position,
        ingested_at as disappeared_at,
        next_ingested_at as reappeared_at,
        timestamp_diff(next_ingested_at, ingested_at, second) as gap_duration_s,
        to_hex(md5(concat(
            coalesce(cast(bike_name as string), ''),
            '|',
            coalesce(cast(ingested_at as string), '')
        ))) as transition_id
    from {{ ref('int_bike_presence') }}
    where
        next_ingested_at is not null  -- drop open transitions
        and timestamp_diff(next_ingested_at, ingested_at, minute) >= 2
)

select
    transition_id,
    bike_name,
    departure_station_id,
    arrival_station_id,
    departure_dock_position,
    arrival_dock_position,
    disappeared_at,
    reappeared_at,
    gap_duration_s,
    bike_electric,
    case
        when
            gap_duration_s >= {{ var('workshop_threshold_hours') }} * 3600
            then 'workshop'
        else 'trip'
    end as transition_type
from transitions
where
    -- different stations: always a trip
    arrival_station_id != departure_station_id
    -- long absence: workshop or bike was away longer than normal cadence
    or gap_duration_s
    > cast({{ var('ingestion_cadence_minutes') }} * 60 * 1.5 as int64)
    -- same station, same-ingest-gap, but dock slot changed → round trip
    or (
        departure_dock_position is not null
        and arrival_dock_position is not null
        and departure_dock_position != arrival_dock_position
    )
