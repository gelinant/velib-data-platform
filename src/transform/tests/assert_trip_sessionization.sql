-- Singular test: assert invariants on fct_trips sessionization logic.
-- Returns zero rows when all invariants hold; returns offending rows with a
-- violation_reason label so the operator can identify which invariant broke.

with trips as (
    select *
    from {{ ref('fct_trips') }}
),

violations as (

    -- 1. Duration must be strictly positive.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'duration_s <= 0' as violation_reason
    from trips
    where duration_s <= 0

    union all

    -- 2. Duration must be below the workshop threshold.
    --    Trips at or above the threshold should have been classified as
    --    workshop visits.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'duration_s >= workshop_threshold ('
        || cast({{ var('workshop_threshold_hours') }} * 3600 as string)
        || 's)' as violation_reason
    from trips
    where duration_s >= {{ var('workshop_threshold_hours') }} * 3600

    union all

    -- 3. fct_trips must exclude same-station transitions.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'departure_station_id = arrival_station_id' as violation_reason
    from trips
    where departure_station_id = arrival_station_id

    union all

    -- 4. Both station IDs must be non-null.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'departure_station_id IS NULL OR arrival_station_id IS NULL'
            as violation_reason
    from trips
    where
        departure_station_id is null
        or arrival_station_id is null

    union all

    -- 5. Arrival must be strictly after departure.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'arrival_ts <= departure_ts' as violation_reason
    from trips
    where arrival_ts <= departure_ts

    union all

    -- 6. ST_DISTANCE must never be negative.
    select
        trip_id,
        departure_ts,
        arrival_ts,
        departure_station_id,
        arrival_station_id,
        duration_s,
        distance_m,
        'distance_m < 0' as violation_reason
    from trips
    where distance_m < 0

)

select *
from violations
