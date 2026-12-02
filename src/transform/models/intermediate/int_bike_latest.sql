select
    bike_name,
    station_id,
    bike_electric,
    bike_rate,
    number_of_rates,
    bike_battery_level,
    bike_block_cause,
    last_seen_at
from (
    select
        bike_name,
        station_id,
        bike_electric,
        bike_rate,
        number_of_rates,
        bike_battery_level,
        bike_block_cause,
        ingested_at as last_seen_at,
        row_number() over (
            partition by bike_name
            order by ingested_at desc, station_id asc
        ) as _rn
    from {{ ref('stg_bikes') }}
)
where _rn = 1