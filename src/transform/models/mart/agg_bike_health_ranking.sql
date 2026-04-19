{{ config(tags=['daily']) }}

with scored as (
    select
        latest.bike_name,
        latest.bike_electric,
        coalesce(trips.total_trips, 0) as total_trips,
        case latest.bike_battery_level
            when '0_SUR_3' then 1.0
            when '1_SUR_3' then 0.66
            when '2_SUR_3' then 0.33
            when '3_SUR_3' then 0.0
            else 0.0
        end as battery_score,
        case
            when latest.number_of_rates < 3 then 0.0
            else greatest(0.0, 1.0 - latest.bike_rate / 5.0)
        end as rating_score,
        coalesce(trips.same_station_ratio, 0.0) as same_station_score,
        least(
            coalesce(trips.hours_since_last_trip, 0) / 168.0, 1.0
        ) as idle_score,
        if(
            latest.bike_block_cause is not null, 1.0, 0.0
        ) as block_score
    from {{ ref('int_bike_latest') }} as latest
    left join {{ ref('int_bike_trip_summary') }} as trips
        on latest.bike_name = trips.bike_name
),

weighted as (
    select
        scored.*,
        {{ var('weight_battery') }} * battery_score
        + {{ var('weight_rating') }} * rating_score
        + {{ var('weight_same_station') }} * same_station_score
        + {{ var('weight_idle') }} * idle_score
        + {{ var('weight_block') }} * block_score as health_score
    from scored
)

select
    bike_name,
    bike_electric,
    total_trips,
    battery_score,
    rating_score,
    same_station_score,
    idle_score,
    block_score,
    health_score,
    rank() over (order by health_score desc) as unhealthy_rank
from weighted
